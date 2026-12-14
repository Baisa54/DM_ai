import os
from typing import Optional

from fastapi import Body, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import requests

from api.schemas import (
    ActionRequest,
    HealthResponse,
    LastRoll,
    MetaResponse,
    PendingRoll,
    ProviderInfo,
    RejectedAction,
    SessionCreateRequest,
    SessionStateResponse,
)
from api.sessions import SessionRecord, SessionStore
from modelo.ai.cliente_factory import crear_cliente_texto
from modelo.game.campaign import SALAS
from modelo.game.characters import PERSONAJES
from modelo.game.items import ITEMS


WEB_PROVIDERS = {
    "demo": {
        "label": "Modo Demo (Offline / Sin API Key)",
        "default_model": "demo-multiagent-v1",
        "env_var": None,
        "requires_api_key": False,
    },
    "groq": {
        "label": "Groq Cloud (Llama 3.3 70B)",
        "default_model": "llama-3.3-70b-versatile",
        "env_var": "GROQ_API_KEY",
        "requires_api_key": True,
    },
    "gemini": {
        "label": "Google Gemini (2.0 Flash)",
        "default_model": "gemini-2.0-flash",
        "env_var": "GEMINI_API_KEY",
        "requires_api_key": True,
    },
    "openai": {
        "label": "OpenAI (GPT-4o mini)",
        "default_model": "gpt-4o-mini",
        "env_var": "OPENAI_API_KEY",
        "requires_api_key": True,
    },
}


def _parse_allowed_origins() -> list[str]:
    raw = os.environ.get(
        "ALLOWED_ORIGINS",
        "https://baisa54.github.io,http://localhost:5173,http://127.0.0.1:5173",
    )
    origins = [o.strip() for o in raw.split(",") if o.strip()]
    return origins or ["https://baisa54.github.io"]


app = FastAPI(
    title="DM-AI Multi-Agent RPG API",
    version="2.0.0",
    description="API REST para el Dungeon Master multi-agente de DM-AI con soporte Demo offline, Cloud y BYOK.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_parse_allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "X-LLM-Provider", "X-LLM-Model", "X-LLM-Api-Key"],
)

store = SessionStore(ttl_seconds=1800, max_sessions=100)


class FallbackDemoClient:
    """
    Envuelve un cliente cloud configurado en el servidor (clave propia del deploy)
    para degradar automáticamente a DemoAIClient si se agota la cuota (429) o falla
    la red externa, evitando errores visibles para visitantes del portfolio.
    """

    def __init__(self, primary_client, provider_name: str):
        self.primary_client = primary_client
        self.provider_name = provider_name
        self.fell_back = False
        self.aviso: Optional[str] = None
        self._demo = None

    def _get_demo(self):
        if self._demo is None:
            from modelo.ai.DemoAIClient import DemoAIClient
            self._demo = DemoAIClient()
        return self._demo

    @staticmethod
    def _es_error_cuota_o_red(exc: Exception) -> bool:
        if isinstance(exc, requests.RequestException):
            return True
        if isinstance(exc, ValueError):
            low = str(exc).lower()
            return any(tok in low for tok in ("429", "quota", "rate"))
        return False

    def _activar_fallback(self):
        self.fell_back = True
        self.aviso = (
            f"Cuota gratuita de {self.provider_name} temporalmente agotada; "
            "turno resuelto automáticamente en Modo Demo."
        )
        return self._get_demo()

    def generar_texto(self, prompt: str) -> str:
        if self.fell_back:
            return self._get_demo().generar_texto(prompt)
        try:
            return self.primary_client.generar_texto(prompt)
        except Exception as exc:
            if self._es_error_cuota_o_red(exc):
                return self._activar_fallback().generar_texto(prompt)
            raise

    def generar_con_herramienta(self, prompt: str, herramienta_schema: dict) -> dict:
        if self.fell_back:
            return self._get_demo().generar_con_herramienta(prompt, herramienta_schema)
        try:
            return self.primary_client.generar_con_herramienta(prompt, herramienta_schema)
        except Exception as exc:
            if self._es_error_cuota_o_red(exc):
                return self._activar_fallback().generar_con_herramienta(prompt, herramienta_schema)
            raise


def _default_provider() -> str:
    prov = os.environ.get("DEFAULT_LLM_PROVIDER", "demo").strip().lower()
    if prov == "chatgpt":
        prov = "openai"
    if prov not in WEB_PROVIDERS:
        return "demo"
    info = WEB_PROVIDERS[prov]
    if info["requires_api_key"]:
        env_var = info["env_var"]
        if not (env_var and os.environ.get(env_var, "").strip()):
            return "demo"
    return prov


def resolver_cliente_request(
    provider_header: Optional[str],
    model_header: Optional[str],
    api_key_header: Optional[str],
):
    """
    Resuelve de forma efímera por request el proveedor LLM (Demo o Cloud/BYOK)
    sin persistir ni registrar ninguna API key.
    """
    prov = (provider_header or _default_provider()).strip().lower()
    if prov == "chatgpt":
        prov = "openai"

    if prov == "ollama":
        raise HTTPException(
            status_code=400,
            detail="El proveedor 'ollama' solo está disponible en la versión de escritorio. Selecciona 'demo', 'groq', 'gemini' u 'openai'.",
        )

    if prov not in WEB_PROVIDERS:
        raise HTTPException(
            status_code=400,
            detail=f"Proveedor '{prov}' no soportado en la web. Opciones válidas: demo, groq, gemini, openai.",
        )

    info = WEB_PROVIDERS[prov]
    resolved_model = (model_header or "").strip() or None

    if not info["requires_api_key"]:
        return prov, crear_cliente_texto(proveedor=prov, modelo=resolved_model)

    byok_key = (api_key_header or "").strip()
    env_var = info["env_var"]
    env_key = os.environ.get(env_var, "").strip() if env_var else ""
    resolved_key = byok_key or env_key

    if not resolved_key:
        raise HTTPException(
            status_code=400,
            detail=(
                f"No hay una API Key configurada para '{prov}'. "
                "Ingresa tu propia API Key en Configuración (BYOK) o cambia al Modo Demo gratuito."
            ),
        )

    cliente = crear_cliente_texto(
        proveedor=prov,
        api_key=resolved_key,
        modelo=resolved_model,
    )
    if not byok_key:
        provider_label = info["label"].split(" ")[0]
        return prov, FallbackDemoClient(cliente, provider_label)
    return prov, cliente


def _map_llm_error(exc: Exception) -> HTTPException:
    if isinstance(exc, HTTPException):
        return exc
    if isinstance(exc, ValueError):
        msg = str(exc)
        low = msg.lower()
        if "401" in low or "unauthorized" in low or "api key" in low and "incorrecta" in low:
            return HTTPException(status_code=401, detail="API Key rechazada por el proveedor (401 Unauthorized).")
        if "429" in low or "quota" in low or "rate" in low:
            return HTTPException(status_code=429, detail="Límite de cuota o tasa alcanzado en el proveedor de IA (429).")
        return HTTPException(status_code=400, detail=msg)
    if isinstance(exc, requests.RequestException):
        return HTTPException(status_code=502, detail="Error de comunicación con el proveedor de IA externo.")
    return HTTPException(status_code=500, detail="Error interno al ejecutar el pipeline multi-agente.")


def _serialize_session(
    record: SessionRecord,
    provider_used: Optional[str] = None,
    accion_rechazada: Optional[RejectedAction] = None,
    aviso: Optional[str] = None,
) -> SessionStateResponse:
    estado_dict = record.campania.get_estado_()
    ubicacion = estado_dict.get("ubicacion")
    estado_payload = {
        **estado_dict,
        "sala_info": SALAS.get(ubicacion, {}),
    }

    msg_raw = record.campania.obtener_mensaje_vista()
    mensaje_payload = {
        "narracion": msg_raw.get("narracion", ""),
        "imagen_resumen": msg_raw.get("imagen_resumen"),
        "narracion_npc": msg_raw.get("narracion_npc"),
        "imagen_npc": msg_raw.get("imagen_npc"),
        "personaje_npc": msg_raw.get("personaje_npc"),
        "emocion_npc": msg_raw.get("emocion_npc"),
    }

    return SessionStateResponse(
        session_id=record.session_id,
        provider=provider_used or record.provider,
        status=record.status,  # type: ignore[arg-type]
        turn_count=record.turn_count,
        pending_roll=record.pending_roll,
        last_roll=record.last_roll,
        accion_rechazada=accion_rechazada,
        aviso=aviso,
        epilogo=record.epilogo,
        estado=estado_payload,
        mensaje=mensaje_payload,
        traza=dict(record.campania.ultima_traza or {}),
    )


def _get_session_or_404(session_id: str) -> SessionRecord:
    record = store.get(session_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Sesión no encontrada o expirada.")
    return record


@app.get("/api/health", response_model=HealthResponse)
def health():
    return HealthResponse(
        status="ok",
        service="dm-ai-api",
        active_sessions=store.count(),
    )


@app.get("/api/meta", response_model=MetaResponse)
def meta():
    providers = []
    for pid, info in WEB_PROVIDERS.items():
        env_var = info["env_var"]
        server_configured = (not info["requires_api_key"]) or bool(
            env_var and os.environ.get(env_var, "").strip()
        )
        providers.append(
            ProviderInfo(
                id=pid,
                label=info["label"],
                default_model=info["default_model"],
                requires_api_key=info["requires_api_key"],
                server_configured=server_configured,
            )
        )

    personajes_publicos = {
        clave: {
            "nombre": datos.get("nombre", clave),
            "raza": datos.get("raza", ""),
            "descripcion": datos.get("descripcion", ""),
            "imagen": datos.get("imagen", ""),
        }
        for clave, datos in PERSONAJES.items()
    }

    return MetaResponse(
        default_provider=_default_provider(),
        providers=providers,
        salas=SALAS,
        personajes=personajes_publicos,
        items=ITEMS,
    )


@app.post("/api/sessions", response_model=SessionStateResponse)
def create_session(
    payload: Optional[SessionCreateRequest] = Body(default=None),
    x_llm_provider: Optional[str] = Header(default=None),
):
    prov_req = (payload.provider if payload and payload.provider else None) or x_llm_provider or _default_provider()
    prov_req = prov_req.strip().lower()
    if prov_req == "chatgpt":
        prov_req = "openai"
    if prov_req not in WEB_PROVIDERS:
        prov_req = _default_provider()

    record = store.create(provider=prov_req)
    return _serialize_session(record)


@app.get("/api/sessions/{session_id}", response_model=SessionStateResponse)
def get_session(session_id: str):
    record = _get_session_or_404(session_id)
    with record.lock:
        return _serialize_session(record)


@app.post("/api/sessions/{session_id}/action", response_model=SessionStateResponse)
def post_action(
    session_id: str,
    payload: ActionRequest,
    x_llm_provider: Optional[str] = Header(default=None),
    x_llm_model: Optional[str] = Header(default=None),
    x_llm_api_key: Optional[str] = Header(default=None),
):
    record = _get_session_or_404(session_id)
    accion_texto = payload.action.strip()
    if not accion_texto:
        raise HTTPException(status_code=422, detail="La acción no puede estar vacía.")

    with record.lock:
        if record.status == "ended":
            raise HTTPException(status_code=409, detail="La partida ya finalizó. Reinicia para jugar otra campaña.")
        if record.status == "awaiting_roll":
            raise HTTPException(status_code=409, detail="Hay una tirada de dado d20 pendiente.")

        prov, cliente = resolver_cliente_request(
            x_llm_provider or record.provider,
            x_llm_model,
            x_llm_api_key,
        )
        record.provider = prov

        try:
            record.campania.recibir_accion_jugador(accion_texto)
            arbitraje = record.campania.arbitrar_accion_jugador(cliente=cliente)

            if not arbitraje.get("accion_valida", False):
                motivo = (
                    arbitraje.get("analisis_inventario_y_entorno")
                    or "El Dungeon Master rechaza esta acción por considerarla imposible o fuera de contexto."
                )
                fell_back = getattr(cliente, "fell_back", False)
                return _serialize_session(
                    record,
                    provider_used="demo" if fell_back else prov,
                    accion_rechazada=RejectedAction(motivo=motivo),
                    aviso=getattr(cliente, "aviso", None) if fell_back else None,
                )

            if arbitraje.get("requiere_tirada", False):
                record.status = "awaiting_roll"
                record.pending_roll = PendingRoll(
                    action=accion_texto,
                    dificultad=int(arbitraje.get("dificultad", 10)),
                    razonamiento=arbitraje.get("analisis_inventario_y_entorno", ""),
                )
                fell_back = getattr(cliente, "fell_back", False)
                return _serialize_session(
                    record,
                    provider_used="demo" if fell_back else prov,
                    aviso=getattr(cliente, "aviso", None) if fell_back else None,
                )

            record.campania.no_requiere_tirada()
            turno = record.campania.resolver_turno_post_tirada(cliente=cliente)
            record.turn_count += 1
            record.last_roll = None
            final = turno.get("final", "sin_final")
            record.status = "ended" if (final and final != "sin_final") else "playing"
            fell_back = getattr(cliente, "fell_back", False)
            return _serialize_session(
                record,
                provider_used="demo" if fell_back else prov,
                aviso=getattr(cliente, "aviso", None) if fell_back else None,
            )
        except Exception as exc:
            raise _map_llm_error(exc)


@app.post("/api/sessions/{session_id}/roll", response_model=SessionStateResponse)
def post_roll(
    session_id: str,
    x_llm_provider: Optional[str] = Header(default=None),
    x_llm_model: Optional[str] = Header(default=None),
    x_llm_api_key: Optional[str] = Header(default=None),
):
    record = _get_session_or_404(session_id)

    with record.lock:
        if record.status != "awaiting_roll" or record.pending_roll is None:
            raise HTTPException(status_code=409, detail="No hay ninguna tirada de dado d20 pendiente.")

        prov, cliente = resolver_cliente_request(
            x_llm_provider or record.provider,
            x_llm_model,
            x_llm_api_key,
        )
        record.provider = prov

        try:
            tirada_res = record.campania.resolver_tirada()
            dificultad = record.campania.get_contexto().get_dificultad()
            turno = record.campania.resolver_turno_post_tirada(cliente=cliente)

            record.turn_count += 1
            record.last_roll = LastRoll(
                tirada=tirada_res["tirada"],
                dificultad=dificultad,
                resultado=tirada_res["resultado"],
            )
            record.pending_roll = None
            final = turno.get("final", "sin_final")
            record.status = "ended" if (final and final != "sin_final") else "playing"
            fell_back = getattr(cliente, "fell_back", False)
            return _serialize_session(
                record,
                provider_used="demo" if fell_back else prov,
                aviso=getattr(cliente, "aviso", None) if fell_back else None,
            )
        except Exception as exc:
            raise _map_llm_error(exc)


@app.post("/api/sessions/{session_id}/ending", response_model=SessionStateResponse)
def post_ending(
    session_id: str,
    x_llm_provider: Optional[str] = Header(default=None),
    x_llm_model: Optional[str] = Header(default=None),
    x_llm_api_key: Optional[str] = Header(default=None),
):
    record = _get_session_or_404(session_id)

    with record.lock:
        final = record.campania.estado.get_final()
        if not final or final == "sin_final":
            raise HTTPException(status_code=409, detail="La campaña aún no ha alcanzado un final.")

        prov, cliente = resolver_cliente_request(
            x_llm_provider or record.provider,
            x_llm_model,
            x_llm_api_key,
        )
        record.provider = prov

        try:
            record.campania.narracion_final(cliente=cliente)
            record.epilogo = record.campania.get_mensaje().get_narracion()
            record.status = "ended"
            fell_back = getattr(cliente, "fell_back", False)
            return _serialize_session(
                record,
                provider_used="demo" if fell_back else prov,
                aviso=getattr(cliente, "aviso", None) if fell_back else None,
            )
        except Exception as exc:
            raise _map_llm_error(exc)


@app.post("/api/sessions/{session_id}/reset", response_model=SessionStateResponse)
def post_reset(
    session_id: str,
    x_llm_provider: Optional[str] = Header(default=None),
):
    prov_req = (x_llm_provider or "").strip().lower() or None
    if prov_req == "chatgpt":
        prov_req = "openai"
    if prov_req and prov_req not in WEB_PROVIDERS:
        prov_req = None

    record = store.reset(session_id, provider=prov_req)
    if record is None:
        raise HTTPException(status_code=404, detail="Sesión no encontrada o expirada.")
    with record.lock:
        return _serialize_session(record)
