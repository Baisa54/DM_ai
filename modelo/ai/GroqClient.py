from modelo.ai.OpenAIClient import OpenAIClient
from modelo.configuracion import ConfigManager


class GroqClient(OpenAIClient):
    """
    Cliente para la API de Groq compatible con OpenAI Chat Completions y Tool Calling.
    """

    GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

    def __init__(self, api_key=None, modelo=None):
        """
        Inicializa el cliente de Groq con soporte para API Key BYOK o variable de entorno GROQ_API_KEY.
        """
        config = ConfigManager()
        resolved_key = api_key.strip() if isinstance(api_key, str) else config.get_groq_key()
        resolved_model = modelo or config.get_modelo_groq()
        super().__init__(
            api_key=resolved_key,
            modelo=resolved_model,
            api_url=self.GROQ_API_URL,
            provider_name="Groq",
        )
