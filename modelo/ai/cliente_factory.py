from modelo.configuracion import ConfigManager


def crear_cliente_texto(proveedor=None, api_key=None, modelo=None):
    """
    Crea una instancia del cliente LLM según el proveedor indicado o la configuración activa.

    Proveedores soportados:
    - 'demo': Simulación offline determinística con tiradas d20 reales (sin API key).
    - 'openai' / 'chatgpt': API de OpenAI (por defecto gpt-4o-mini).
    - 'groq': API de Groq compatible con OpenAI (por defecto llama-3.3-70b-versatile).
    - 'gemini': API de Google Gemini (por defecto gemini-2.0-flash).
    - 'ollama': Inferencia local offline vía Ollama.
    """
    config = ConfigManager()
    prov = (proveedor if proveedor is not None else config.get_proveedor_texto()).lower().strip()

    if prov == "demo":
        from modelo.ai.DemoAIClient import DemoAIClient
        return DemoAIClient()
    if prov in ("openai", "chatgpt"):
        from modelo.ai.OpenAIClient import OpenAIClient
        return OpenAIClient(api_key=api_key, modelo=modelo)
    if prov == "groq":
        from modelo.ai.GroqClient import GroqClient
        return GroqClient(api_key=api_key, modelo=modelo)
    if prov == "gemini":
        from modelo.ai.GeminiClient import GeminiClient
        return GeminiClient(api_key=api_key, modelo=modelo or "gemini-2.0-flash")

    from modelo.ai.LocalAICLient import LocalAIClient
    return LocalAIClient()


def obtener_cliente_texto():
    """
    Retorna la instancia del cliente de IA configurado globalmente en ConfigManager.
    """
    return crear_cliente_texto()
