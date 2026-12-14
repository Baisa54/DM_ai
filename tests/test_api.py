from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_health_y_meta_sin_filtrar_claves():
    r_health = client.get("/api/health")
    assert r_health.status_code == 200
    assert r_health.json()["status"] == "ok"

    r_meta = client.get("/api/meta")
    assert r_meta.status_code == 200
    meta = r_meta.json()
    provider_ids = [p["id"] for p in meta["providers"]]
    assert "demo" in provider_ids
    assert "entrada_cueva" in meta["salas"]
    assert "prompt_visual" not in meta["personajes"]["heroe"]


def test_session_404_y_ciclo_completo_demo_con_d20():
    assert client.get("/api/sessions/inexistente").status_code == 404

    r_create = client.post("/api/sessions", json={"provider": "demo"})
    assert r_create.status_code == 200
    s = r_create.json()
    sid = s["session_id"]
    assert s["status"] == "playing"
    assert s["estado"]["ubicacion"] == "entrada_cueva"

    # Acción imposible rechazada sin romper estado
    r_inv = client.post(f"/api/sessions/{sid}/action", json={"action": "disparo un rayo láser"})
    assert r_inv.status_code == 200
    assert r_inv.json()["accion_rechazada"] is not None
    assert r_inv.json()["status"] == "playing"

    # Recoger comida (trivial, sin tirada)
    r_food = client.post(f"/api/sessions/{sid}/action", json={"action": "recojo la comida"})
    assert r_food.status_code == 200
    assert "comida" in r_food.json()["estado"]["objetos_heroe"]

    # Avanzar a puerta_goblins
    r_move = client.post(f"/api/sessions/{sid}/action", json={"action": "avanzo hacia la cueva"})
    assert r_move.status_code == 200
    assert r_move.json()["estado"]["ubicacion"] == "puerta_goblins"

    # Acción riesgosa -> awaiting_roll
    r_risk = client.post(
        f"/api/sessions/{sid}/action",
        json={"action": "les doy comida y los persuado para tomar la llave"},
    )
    assert r_risk.status_code == 200
    risk_data = r_risk.json()
    assert risk_data["status"] == "awaiting_roll"
    assert risk_data["pending_roll"]["dificultad"] in (5, 10, 15, 20)

    # No permite enviar otra acción mientras hay tirada pendiente
    r_conflict = client.post(f"/api/sessions/{sid}/action", json={"action": "miro alrededor"})
    assert r_conflict.status_code == 409

    # Lanzar d20 real
    r_roll = client.post(f"/api/sessions/{sid}/roll")
    assert r_roll.status_code == 200
    roll_data = r_roll.json()
    assert 1 <= roll_data["last_roll"]["tirada"] <= 20
    assert roll_data["pending_roll"] is None
    assert "arbitro" in roll_data["traza"]
    assert "orquestador" in roll_data["traza"]
    assert "verificador_finales" in roll_data["traza"]


def test_escape_epilogo_y_reset():
    sid = client.post("/api/sessions", json={"provider": "demo"}).json()["session_id"]

    r_esc = client.post(f"/api/sessions/{sid}/action", json={"action": "decido huir de la cueva hacia el bosque"})
    assert r_esc.status_code == 200
    assert r_esc.json()["status"] == "ended"
    assert r_esc.json()["estado"]["final"] == "Escape"

    r_end = client.post(f"/api/sessions/{sid}/ending")
    assert r_end.status_code == 200
    assert r_end.json()["epilogo"]

    r_reset = client.post(f"/api/sessions/{sid}/reset")
    assert r_reset.status_code == 200
    reset_data = r_reset.json()
    assert reset_data["status"] == "playing"
    assert reset_data["estado"]["ubicacion"] == "entrada_cueva"
    assert reset_data["turn_count"] == 0
    assert reset_data["epilogo"] is None


def test_validacion_byok_y_cors(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    sid = client.post("/api/sessions", json={"provider": "demo"}).json()["session_id"]

    r_ollama = client.post(
        f"/api/sessions/{sid}/action",
        json={"action": "miro alrededor"},
        headers={"X-LLM-Provider": "ollama"},
    )
    assert r_ollama.status_code == 400

    r_groq_sin_key = client.post(
        f"/api/sessions/{sid}/action",
        json={"action": "miro alrededor"},
        headers={"X-LLM-Provider": "groq"},
    )
    assert r_groq_sin_key.status_code == 400

    r_cors = client.options(
        "/api/health",
        headers={
            "Origin": "https://baisa54.github.io",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert r_cors.status_code == 200
    assert r_cors.headers.get("access-control-allow-origin") == "https://baisa54.github.io"


def test_default_provider_inteligente_con_y_sin_groq_key(monkeypatch):
    monkeypatch.setenv("DEFAULT_LLM_PROVIDER", "groq")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    r_sin_key = client.get("/api/meta")
    assert r_sin_key.status_code == 200
    assert r_sin_key.json()["default_provider"] == "demo"

    monkeypatch.setenv("GROQ_API_KEY", "gsk-server-test-key")
    r_con_key = client.get("/api/meta")
    assert r_con_key.status_code == 200
    assert r_con_key.json()["default_provider"] == "groq"


def test_fallback_automatico_a_demo_en_cuota_servidor_vs_byok(monkeypatch):
    class Quota429Client:
        def generar_texto(self, prompt):
            raise ValueError("Límite de cuota alcanzado (Error 429: Rate Limit)")

        def generar_con_herramienta(self, prompt, herramienta_schema):
            raise ValueError("Límite de cuota alcanzado (Error 429: Rate Limit)")

    monkeypatch.setenv("DEFAULT_LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "gsk-server-test-key")
    monkeypatch.setattr("api.main.crear_cliente_texto", lambda **kwargs: Quota429Client())

    sid = client.post("/api/sessions").json()["session_id"]

    # Clave del servidor -> cae automáticamente a DemoAIClient con aviso
    r_server = client.post(f"/api/sessions/{sid}/action", json={"action": "recojo la comida"})
    assert r_server.status_code == 200
    data_server = r_server.json()
    assert data_server["provider"] == "demo"
    assert data_server["aviso"]
    assert "Demo" in data_server["aviso"]
    assert "comida" in data_server["estado"]["objetos_heroe"]

    # Clave BYOK del usuario -> devuelve 429 real sin enmascarar
    r_byok = client.post(
        f"/api/sessions/{sid}/action",
        json={"action": "miro alrededor"},
        headers={"X-LLM-Provider": "groq", "X-LLM-Api-Key": "gsk-user-byok"},
    )
    assert r_byok.status_code == 429
