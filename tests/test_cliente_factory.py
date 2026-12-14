import pytest

from modelo.ai.DemoAIClient import DemoAIClient
from modelo.ai.GeminiClient import GeminiClient
from modelo.ai.GroqClient import GroqClient
from modelo.ai.OpenAIClient import OpenAIClient, _sanitizar_schema_openai
from modelo.ai.cliente_factory import crear_cliente_texto
from modelo.ai.dialogador import HERRAMIENTA_EXTRAER_DIALOGO
from modelo.configuracion import ConfigManager


def test_crear_cliente_demo():
    cliente = crear_cliente_texto(proveedor="demo")
    assert isinstance(cliente, DemoAIClient)


def test_crear_cliente_openai_y_groq_byok_sin_mutar_config():
    cfg = ConfigManager()
    prov_original = cfg.get_proveedor_texto()

    openai_cli = crear_cliente_texto(
        proveedor="openai",
        api_key="sk-test-byok",
        modelo="gpt-4o-mini",
    )
    assert isinstance(openai_cli, OpenAIClient)
    assert openai_cli.api_key == "sk-test-byok"
    assert openai_cli.modelo == "gpt-4o-mini"

    groq_cli = crear_cliente_texto(
        proveedor="groq",
        api_key="gsk-test-byok",
        modelo="llama-3.3-70b-versatile",
    )
    assert isinstance(groq_cli, GroqClient)
    assert groq_cli.api_key == "gsk-test-byok"
    assert groq_cli.api_url == GroqClient.GROQ_API_URL
    assert cfg.get_proveedor_texto() == prov_original


def test_crear_cliente_gemini_sin_key_lanza_error_claro(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    cfg = ConfigManager()
    monkeypatch.setattr(cfg, "get_gemini_key", lambda: "")

    with pytest.raises(ValueError, match="Gemini"):
        crear_cliente_texto(proveedor="gemini", api_key="")


def test_crear_cliente_gemini_byok():
    cliente = crear_cliente_texto(
        proveedor="gemini",
        api_key="AIzaSyTestKeySoloParaInicializacion",
        modelo="gemini-2.0-flash",
    )
    assert isinstance(cliente, GeminiClient)
    assert cliente.modelo == "gemini-2.0-flash"


def test_sanitizar_schema_openai_remueve_nullable():
    params = _sanitizar_schema_openai(HERRAMIENTA_EXTRAER_DIALOGO["parameters"])
    assert "nullable" not in params["properties"]["Personaje"]
    assert "nullable" not in params["properties"]["Emocion"]
    assert "nullable" not in params["properties"]["dialogo"]
    # El esquema original no debe haber sido mutado
    assert HERRAMIENTA_EXTRAER_DIALOGO["parameters"]["properties"]["Personaje"]["nullable"] is True


def test_config_manager_prioriza_variables_de_entorno(monkeypatch):
    cfg = ConfigManager()
    monkeypatch.setenv("OPENAI_API_KEY", "env-openai-key")
    monkeypatch.setenv("GEMINI_API_KEY", "env-gemini-key")
    monkeypatch.setenv("GROQ_API_KEY", "env-groq-key")

    assert cfg.get_openai_key() == "env-openai-key"
    assert cfg.get_gemini_key() == "env-gemini-key"
    assert cfg.get_groq_key() == "env-groq-key"
