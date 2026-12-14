#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#
# GeminiClient
#
# GeminiClient es el cliente que se utiliza para comunicarse con la IA local
# La idea es que tenga metodos para generar texto, imagenes y JSON.
# 
# - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
# ELEMENTOS
#
# @ GeminiClient, clase que se encarga de comunicarse con Genai a traves de un 
#   prompt, ya sea para generar texto, imagenes o JSON. Lo hace a traves de API_key
#   Que de momento esta HardCodeada. 
#
# - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
# ToDo
# 
# --> No depender de API_key en el codigo (Dependencia del sistema)
# --> Que pueda elegir entre varios modelos
# --> Que pueda elegir entre varios proveedores
# - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
# INPUTS
# 
# @ _retry, funcion que se encarga de reintentar la peticion a la IA en caso de 
#   que falle. Recibe como parametro la funcion que se encarga de hacer la peticion
#   y el numero maximo de reintentos.
# @ _call, funcion que se encarga de hacer la peticion a la IA
#   --> Recibe el modelo y el prompt
#   --> Devuelve la respuesta
# @ generar_texto, funcion que se encarga de generar texto
#   --> Recibe el prompt
#   --> Devuelve el texto generado
# @ generar_imagen, funcion que se encarga de generar imagenes
#   --> Recibe el prompt y las imagenes de referencia
#   --> Devuelve la imagen generada
# @ generar_json, funcion que se encarga de generar JSON
#   --> Recibe el prompt
#   --> Devuelve el JSON generado
# @ generar_json, funcion que se encarga de generar JSON
#
# - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
# Imports
import json
# json para el manejo de datos
import os
# os para el manejo de archivos
import time
# time para el manejo de tiempos
import random
# random para el manejo de aleatoriedad
from google import genai
# genai para el manejo de la IA
from PIL import Image
# Image para el manejo de imagenes
#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#

class GeminiClient:
    """
    Cliente encapsulador para peticiones a la API oficial de Google Gemini.
    """

    def __init__(self, api_key=None, modelo="gemini-2.0-flash"):
        """
        Inicializa el cliente de Gemini permitiendo inyectar una API Key BYOK o usar ConfigManager.
        """
        from modelo.configuracion import ConfigManager
        self.config = ConfigManager()
        resolved_key = api_key.strip() if isinstance(api_key, str) else self.config.get_gemini_key()
        if not resolved_key:
            raise ValueError("No se encontró una API Key de Gemini configurada.")

        self.modelo = modelo or "gemini-2.0-flash"
        self.client = genai.Client(
            api_key=resolved_key
        )

    # --------------------------------------------------
    # CORE CALL (interno)
    # --------------------------------------------------
    def _call(self, model, contents):
        """
        Llama al método de generación de contenido del cliente oficial de Gemini.
        """
        return self.client.models.generate_content(
            model=model,
            contents=contents
        )

    # --------------------------------------------------
    # RETRY WRAPPER
    # --------------------------------------------------
    def _retry(self, func, max_reintentos=5):
        """
        Envuelve una función en una estrategia de reintentos exponenciales.
        """
        for intento in range(max_reintentos):

            try:
                return func()

            except Exception as e:

                print(f"[Gemini Error] {e}")

                error_texto = str(e)

                errores_sin_retry = [
                    "429",
                    "400",
                    "401",
                    "403"
                ]

                if any(
                    codigo in error_texto
                    for codigo in errores_sin_retry
                ):
                    raise e

                espera = (2 ** intento) + random.uniform(0, 1)

                print(
                    f"[Retry] intento {intento+1}/{max_reintentos} en {espera:.2f}s"
                )

                time.sleep(espera)

        raise Exception("Gemini falló después de múltiples intentos")

    # --------------------------------------------------
    # TEXTO
    # --------------------------------------------------
    def generar_texto(
        self,
        prompt,
        modelo=None
    ):
        """
        Genera una respuesta en texto plano a partir de un prompt dado.
        """
        target_model = modelo or self.modelo

        def request():
            """Ejecuta la petición de texto a la API de Gemini."""
            return self._call(target_model, prompt).text

        return self._retry(request)

    # --------------------------------------------------
    # TOOL CALLING
    # --------------------------------------------------
    def generar_con_herramienta(
        self,
        prompt,
        herramienta_schema,
        modelo=None
    ):
        """
        Realiza una llamada a Gemini forzando el uso de una herramienta/función declarada en el esquema.
        """
        from google.genai import types

        target_model = modelo or self.modelo

        func_decl = types.FunctionDeclaration(
            name=herramienta_schema["name"],
            description=herramienta_schema.get("description", ""),
            parameters=herramienta_schema["parameters"]
        )

        tool = types.Tool(function_declarations=[func_decl])
        tool_config = types.ToolConfig(
            function_calling_config=types.FunctionCallingConfig(
                mode="ANY",
                allowed_function_names=[herramienta_schema["name"]]
            )
        )

        config = types.GenerateContentConfig(
            tools=[tool],
            tool_config=tool_config,
            temperature=0.0
        )

        def normalizar_booleanos(d):
            if isinstance(d, dict):
                for k, v in d.items():
                    if isinstance(v, str):
                        v_low = v.lower().strip()
                        if v_low == "true":
                            d[k] = True
                        elif v_low == "false":
                            d[k] = False
                    elif isinstance(v, (dict, list)):
                        normalizar_booleanos(v)
            elif isinstance(d, list):
                for i, v in enumerate(d):
                    if isinstance(v, str):
                        v_low = v.lower().strip()
                        if v_low == "true":
                            d[i] = True
                        elif v_low == "false":
                            d[i] = False
                    elif isinstance(v, (dict, list)):
                        normalizar_booleanos(v)
            return d

        def request():
            """Ejecuta la petición de herramienta a Gemini."""
            response = self.client.models.generate_content(
                model=target_model,
                contents=prompt,
                config=config
            )

            if response.function_calls:
                for call in response.function_calls:
                    if call.name == herramienta_schema["name"]:
                        args = call.args if isinstance(call.args, dict) else dict(call.args)
                        return normalizar_booleanos(args)

            raise ValueError(f"Gemini no utilizó la herramienta {herramienta_schema['name']}")

        return self._retry(request)

    # --------------------------------------------------
    # IMAGEN
    # --------------------------------------------------
    def generar_imagen(
        self,
        prompt,
        imagenes_referencia=None,
        modelo="gemini-2.0-flash-preview-image-generation"
    ):
        """
        Genera una imagen utilizando Gemini Imagen a partir del prompt y opcionales imágenes de referencia.
        """
        def request():
            """Ejecuta la generación de imagen multimodal con Gemini."""
            contenidos = [prompt]

            if imagenes_referencia:

                for ruta in imagenes_referencia:
                    contenidos.append(Image.open(ruta))

            return self._call(modelo, contenidos)

        return self._retry(request)

    # --------------------------------------------------
    # JSON
    # --------------------------------------------------
    def generar_json(
        self,
        prompt,
        modelo="gemini-2.0-flash-lite"
    ):
        """
        Genera y parsea una respuesta estructurada en formato JSON desde Gemini.
        """
        def request():
            """Ejecuta la solicitud y parsea la respuesta JSON de Gemini."""
            respuesta = self._call(modelo, prompt)
            print("================================")
            print("RESPUESTA GEMINI:")
            print(respuesta.text)
            print("================================")
            return json.loads(respuesta.text)

        return self._retry(request)