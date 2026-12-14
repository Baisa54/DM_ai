#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#-#
# Generador de imagen de escena
#
# Generador de imagen de escena es el encargado de generar imagenes de la escena
# a partir de una descripcion y los personajes.
# 
# - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
# ELEMENTOS
#
# @ Generador de imagen de escena, funcion que se encarga de generar imagenes de la escena
#   a partir de una descripcion y los personajes.
#
# - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
# INPUTS
# 
# @ Generador de imagen de escena, recibe como parametro la descripcion de la escena
#   y los personajes.
#   --> Devuelve la imagen generada
#
# - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - -
# Imports
from modelo.configuracion import ConfigManager

PROMPT_IMAGEN_ESCENA = """
Fantasy RPG illustration.

Style:
Dungeons and Dragons.
Dark Fantasy.
High quality concept art.
Digital painting.
Cinematic lighting.
Detailed environment.

Rules:

* Show only the characters described.
* Respect character appearance.
* No text.
* No captions.
* No speech bubbles.
* No UI.
* Single coherent scene.
* STRICT SAFETY POLICY: Absolutely NO blood, NO gore, NO mutilation, and NO extreme violence. Keep the violence PG-13 (suggested combat, dramatic poses, but no graphic details or wounds).
  """

def generar_imagen_escena(
    narracion,
    prompts_personajes,
    descripcion_entorno="",
    rutas_imagenes=None,
    cliente=None
    ):
    """
    Construye el prompt optimizado y llama a la API de IA de imágenes (HuggingFace o Gemini) para ilustrar la escena.
    
    Args:
        narracion (str): Texto narrativo del turno.
        prompts_personajes (list): Lista de descripciones visuales de los personajes.
        descripcion_entorno (str): Descripción de la sala o entorno.
        rutas_imagenes (list): Rutas a imágenes de referencia visual.
        
    Returns:
        str: Ruta a la imagen generada guardada localmente o None si falla.
    """
    personajes = "\n".join(prompts_personajes)

    prompt_instrucciones = f"""
    Eres un experto en redactar prompts para generadores de imágenes por IA (tipo Midjourney/DALL-E).
    Necesito que crees UN SOLO prompt en INGLÉS detallado y optimizado basado en esta narración, personajes y el entorno físico real de la sala.
    Debe centrarse puramente en la parte visual: iluminación, composición, aspecto de los personajes y el entorno.
    
    {PROMPT_IMAGEN_ESCENA}

    OFFICIAL SCENE ENVIRONMENT / BACKGROUND:
    {descripcion_entorno}

    CHARACTERS:
    {personajes}

    NARRATION (WHAT IS HAPPENING):
    {narracion}
    
    DEVUELVE ÚNICA Y EXCLUSIVAMENTE EL PROMPT EN INGLÉS, SIN INTRODUCCIONES NI COMILLAS NI NOTAS ADICIONALES.
    """
    config = ConfigManager()
    if not config.get_generar_imagenes():
        print("[INFO] Generación visual desactivada: omitiendo prompt y renderizado.")
        return None

    print("\n" + "=" * 80)
    print("OPTIMIZANDO PROMPT DE ESCENA...")
    try:
        if cliente is None:
            from modelo.ai.cliente_factory import obtener_cliente_texto
            cliente = obtener_cliente_texto()
        prompt_optimizado = cliente.generar_texto(prompt_instrucciones).strip()
        print("PROMPT OPTIMIZADO GENERADO:")
        print(prompt_optimizado)
        print("=" * 80)

        config = ConfigManager()
        if config.get_proveedor_imagen() == "gemini":
            from modelo.ai.GeminiClient import GeminiClient
            gemini = GeminiClient()
            return gemini.generar_imagen(
                prompt=prompt_optimizado,
                imagenes_referencia=rutas_imagenes
            )
        else:
            from modelo.ai.LocalAICLient import LocalAIClient
            return LocalAIClient().generar_imagen(prompt_optimizado)

    except Exception as e:
        print("\n[ERROR GENERANDO IMAGEN]")
        print(str(e))
        return None
