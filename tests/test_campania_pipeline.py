from modelo.clases.Campania import Campania


class FakeLLMClient:
    """Cliente LLM determinístico de prueba para validar el pipeline multi-agente."""

    def __init__(self, respuestas_herramienta=None, textos=None):
        self.respuestas_herramienta = list(respuestas_herramienta or [])
        self.textos = list(textos or [])
        self.llamadas = []

    def generar_con_herramienta(self, prompt, herramienta_schema):
        nombre = herramienta_schema["name"]
        self.llamadas.append(("tool", nombre, prompt))
        if not self.respuestas_herramienta:
            raise AssertionError(f"Sin respuesta fake para herramienta {nombre}")
        return self.respuestas_herramienta.pop(0)

    def generar_texto(self, prompt):
        self.llamadas.append(("text", prompt))
        if not self.textos:
            return "Narración por defecto."
        return self.textos.pop(0)


def _orquestador_base(**kwargs):
    data = {
        "vida": {
            "heroe": "Sin cambios",
            "companero": "Sin cambios",
            "goblin": "Sin cambios",
            "princesa": "Sin cambios",
            "osgo": "Sin cambios",
        },
        "objeto": {"heroe": "Sin cambios", "name_obj": ""},
        "sala": "Sin cambios",
        "npc_habla": False,
        "accion_Jugador": "Accion de prueba",
    }
    data.update(kwargs)
    return data


def test_accion_invalida_detiene_flujo_antes_de_tirar():
    cliente = FakeLLMClient(
        respuestas_herramienta=[
            {
                "analisis_inventario_y_entorno": "No tienes magia.",
                "accion_valida": False,
                "requiere_tirada": False,
                "dificultad": 0,
            }
        ]
    )
    campania = Campania(cliente=cliente)
    campania.recibir_accion_jugador("lanzo bola de fuego")
    res = campania.arbitrar_accion_jugador()

    assert res["accion_valida"] is False
    assert campania.get_contexto().get_accion_valida() is False
    assert campania.get_contexto().get_resultado_d20() is None


def test_accion_trivial_usa_no_requiere_tirada():
    cliente = FakeLLMClient(
        respuestas_herramienta=[
            {
                "analisis_inventario_y_entorno": "Acción trivial.",
                "accion_valida": True,
                "requiere_tirada": False,
                "dificultad": 0,
            },
            _orquestador_base(objeto={"heroe": "obtiene", "name_obj": "comida"}),
            {"razonamiento": "Sigue la partida.", "final": "sin_final"},
        ],
        textos=["Recoges las provisiones del suelo."],
    )
    campania = Campania(cliente=cliente)
    campania.recibir_accion_jugador("recojo la comida")
    arbitraje = campania.arbitrar_accion_jugador()
    assert arbitraje["requiere_tirada"] is False

    campania.no_requiere_tirada()
    assert campania.get_contexto().get_resultado_d20() == "exito"

    turno = campania.resolver_turno_post_tirada()
    assert "comida" in campania.estado.objetos_heroe
    assert turno["final"] == "sin_final"


def test_accion_con_tirada_d20_y_transicion_salud():
    cliente = FakeLLMClient(
        respuestas_herramienta=[
            {
                "analisis_inventario_y_entorno": "Combate riesgoso.",
                "accion_valida": True,
                "requiere_tirada": True,
                "dificultad": 10,
            },
            _orquestador_base(vida={"heroe": "daño", "companero": "Sin cambios", "goblin": "Sin cambios", "princesa": "Sin cambios", "osgo": "Sin cambios"}),
            {"razonamiento": "Continúa.", "final": "sin_final"},
            _orquestador_base(vida={"heroe": "daño", "companero": "Sin cambios", "goblin": "Sin cambios", "princesa": "Sin cambios", "osgo": "Sin cambios"}),
            {"razonamiento": "Continúa.", "final": "sin_final"},
            _orquestador_base(vida={"heroe": "se cura", "companero": "Sin cambios", "goblin": "Sin cambios", "princesa": "Sin cambios", "osgo": "Sin cambios"}),
            {"razonamiento": "Continúa.", "final": "sin_final"},
            _orquestador_base(vida={"heroe": "daño", "companero": "Sin cambios", "goblin": "Sin cambios", "princesa": "Sin cambios", "osgo": "Sin cambios"}),
            {"razonamiento": "Continúa.", "final": "sin_final"},
            _orquestador_base(vida={"heroe": "daño", "companero": "Sin cambios", "goblin": "Sin cambios", "princesa": "Sin cambios", "osgo": "Sin cambios"}),
            {"razonamiento": "Murió el héroe.", "final": "muerte heroe"},
            _orquestador_base(vida={"heroe": "se cura", "companero": "Sin cambios", "goblin": "Sin cambios", "princesa": "Sin cambios", "osgo": "Sin cambios"}),
            {"razonamiento": "Sigue muerto.", "final": "muerte heroe"},
        ],
        textos=["T1", "T2", "T3", "T4", "T5", "T6"],
    )
    campania = Campania(cliente=cliente)
    campania.recibir_accion_jugador("ataco con mi espada")
    campania.arbitrar_accion_jugador()
    tirada = campania.resolver_tirada()
    assert 1 <= tirada["tirada"] <= 20
    assert tirada["resultado"] in ("pifia", "critico", "exito", "fracaso")

    # normal -> herido -> gravemente_herido -> herido -> gravemente_herido -> muerto -> muerto
    campania.resolver_turno_post_tirada()
    assert campania.estado.get_estado_personaje("heroe") == "herido"
    campania.resolver_turno_post_tirada()
    assert campania.estado.get_estado_personaje("heroe") == "gravemente_herido"
    campania.resolver_turno_post_tirada()
    assert campania.estado.get_estado_personaje("heroe") == "herido"
    campania.resolver_turno_post_tirada()
    assert campania.estado.get_estado_personaje("heroe") == "gravemente_herido"
    campania.resolver_turno_post_tirada()
    assert campania.estado.get_estado_personaje("heroe") == "muerto"
    campania.resolver_turno_post_tirada()
    assert campania.estado.get_estado_personaje("heroe") == "muerto"


def test_orquestador_rechaza_salto_de_sala_invalido():
    cliente = FakeLLMClient(
        respuestas_herramienta=[
            _orquestador_base(sala="sala_osgo"),
            {"razonamiento": "Continúa.", "final": "sin_final"},
        ],
        textos=["Sigues en la entrada."],
    )
    campania = Campania(cliente=cliente)
    campania.recibir_accion_jugador("salto directo a sala_osgo")
    campania.no_requiere_tirada()
    campania.resolver_turno_post_tirada()
    assert campania.estado.get_ubicacion() == "entrada_cueva"


def test_regresion_orden_dialogador_sobre_narracion_actual_y_limpieza():
    cliente = FakeLLMClient(
        respuestas_herramienta=[
            # Turno 1: npc_habla=True -> debe dialogar sobre la narración del Turno 1
            _orquestador_base(npc_habla=True),
            {
                "narracion_analisis": "Aelar habla en el turno actual.",
                "Personaje": "companero",
                "Emocion": "alerta" if False else "neutral",
                "dialogo": "Cuidado con esa sombra",
            },
            {"razonamiento": "Continúa.", "final": "sin_final"},
            # Turno 2: npc_habla=False -> debe limpiar el diálogo previo
            _orquestador_base(npc_habla=False),
            {"razonamiento": "Continúa.", "final": "sin_final"},
        ],
        textos=[
            'Aelar susurra: "Cuidado con esa sombra".',
            "Avanzas en silencio por el sendero.",
        ],
    )
    campania = Campania(cliente=cliente)
    campania.mensaje.set_narracion('Texto viejo: "Diálogo obsoleto".')

    campania.recibir_accion_jugador("hablo con Aelar")
    campania.no_requiere_tirada()
    campania.orquestador()
    # Antes de narracion(), aún no debe haber diálogo extraído del turno anterior
    assert campania.get_mensaje().hay_dialogo_npc() is False

    campania.narracion()
    msg1 = campania.obtener_mensaje_vista()
    assert campania.get_mensaje().hay_dialogo_npc() is True
    assert msg1["narracion_npc"] == "Cuidado con esa sombra"
    assert msg1["personaje_npc"] == "companero"
    assert msg1["emocion_npc"] == "neutral"
    assert msg1["imagen_npc"] == "modelo/game/assets/aelar.png"
    assert "Cuidado con esa sombra" not in msg1["narracion"]

    # Verificar que el prompt del dialogador recibió la narración NUEVA, no la vieja
    llamadas_dialogador = [c for c in cliente.llamadas if c[0] == "tool" and c[1] == "extraer_dialogo_npc"]
    assert len(llamadas_dialogador) == 1
    assert "Cuidado con esa sombra" in llamadas_dialogador[0][2]
    assert "Diálogo obsoleto" not in llamadas_dialogador[0][2]

    campania.verificar_finales()

    # Turno 2: sin diálogo -> limpia datos previos de NPC
    campania.recibir_accion_jugador("avanzo")
    campania.no_requiere_tirada()
    campania.resolver_turno_post_tirada()
    msg2 = campania.obtener_mensaje_vista()
    assert campania.get_mensaje().hay_dialogo_npc() is False
    assert "narracion_npc" not in msg2


def test_final_y_narracion_final():
    cliente = FakeLLMClient(
        respuestas_herramienta=[
            _orquestador_base(),
            {"razonamiento": "El héroe escapó.", "final": "Escape"},
        ],
        textos=[
            "Huyes hacia el bosque exterior.",
            "Epílogo: sobreviviste pero nunca supiste qué había dentro.",
        ],
    )
    campania = Campania(cliente=cliente)
    campania.recibir_accion_jugador("escapo de la cueva")
    campania.no_requiere_tirada()
    turno = campania.resolver_turno_post_tirada()
    assert turno["final"] == "Escape"

    campania.narracion_final()
    assert "Epílogo" in campania.obtener_mensaje_vista()["narracion"]
