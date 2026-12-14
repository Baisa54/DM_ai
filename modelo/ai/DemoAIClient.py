import json
import re
import unicodedata


def _normalizar(texto: str) -> str:
    """Convierte texto a minúsculas sin tildes para coincidencia robusta de intenciones."""
    if not texto:
        return ""
    nfkd = unicodedata.normalize("NFKD", texto.lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _extraer_bloque(prompt: str, tag: str) -> str:
    """Extrae el contenido entre <tag> y </tag> desde un prompt."""
    patron = rf"<{tag}>\s*(.*?)\s*</{tag}>"
    match = re.search(patron, prompt, re.DOTALL)
    return match.group(1).strip() if match else ""


def _extraer_json_bloque(prompt: str, tag: str) -> dict:
    """Extrae y parsea un bloque JSON etiquetado dentro de un prompt."""
    raw = _extraer_bloque(prompt, tag)
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {}


class DemoAIClient:
    """
    Cliente de IA simulado/offline para demostración gratuita sin API Keys.
    Implementa exactamente los contratos `generar_texto` y `generar_con_herramienta`
    para los 5 agentes de DM-AI manteniendo coherencia de mapa, inventario,
    diálogos de NPCs, finales y tiradas d20 reales.
    """

    def generar_con_herramienta(self, prompt: str, herramienta_schema: dict) -> dict:
        nombre = herramienta_schema.get("name", "")
        if nombre == "evaluar_accion_jugador":
            return self._arbitrar(prompt)
        if nombre == "actualizar_estado":
            return self._orquestar(prompt)
        if nombre == "extraer_dialogo_npc":
            return self._dialogar(prompt)
        if nombre == "verificar_final_juego":
            return self._verificar_final(prompt)
        raise ValueError(f"Herramienta no soportada por DemoAIClient: {nombre}")

    def generar_texto(self, prompt: str) -> str:
        if "FINALES POSIBLES" in prompt or "NarradorFinal" in prompt or "FINAL DEFINITIVO" in prompt:
            return self._narrar_final(prompt)
        return self._narrar_turno(prompt)

    # --------------------------------------------------
    # 1. ÁRBITRO DE ACCIÓN
    # --------------------------------------------------
    def _arbitrar(self, prompt: str) -> dict:
        ctx = _extraer_json_bloque(prompt, "contexto_actual")
        accion_raw = ctx.get("accion_jugador", "")
        accion = _normalizar(accion_raw)
        estado = ctx.get("estado_partida", {})
        ubicacion = estado.get("ubicacion", "entrada_cueva")
        inventario = [_normalizar(x) for x in estado.get("objetos_heroe", [])]
        personajes = [_normalizar(x) for x in estado.get("personajes_presentes", [])]
        estados_pj = estado.get("estados_personajes", {})
        objetos_suelo = [_normalizar(x) for x in ctx.get("entorno_fisico_actual", {}).get("objetos_en_el_suelo", [])]

        if not accion.strip():
            return {
                "analisis_inventario_y_entorno": "La acción está vacía.",
                "accion_valida": False,
                "requiere_tirada": False,
                "dificultad": 0,
            }

        # Elementos imposibles / fuera de género / magia / armas inexistentes
        imposibles = [
            "laser", "pistola", "rifle", "escopeta", "ametralladora", "bomba",
            "granada", "misil", "tanque", "helicoptero", "avion", "moto", "auto",
            "celular", "telefono", "internet", "magia", "hechizo", "conjuro",
            "bola de fuego", "teletransport", "volar", "vuelo", "invoco", "invocar",
            "dragon", "sable de luz",
        ]
        if any(p in accion for p in imposibles):
            return {
                "analisis_inventario_y_entorno": "El héroe no posee tecnología moderna ni poderes mágicos en esta campaña.",
                "accion_valida": False,
                "requiere_tirada": False,
                "dificultad": 0,
            }

        # Uso de objetos que no están en el inventario
        if ("arco" in accion or "flecha" in accion) and "aelar" not in accion and "companero" not in accion:
            return {
                "analisis_inventario_y_entorno": "El héroe no lleva un arco en su inventario (solo Aelar posee arco).",
                "accion_valida": False,
                "requiere_tirada": False,
                "dificultad": 0,
            }
        if any(w in accion for w in ("uso la antorcha", "enciendo la antorcha", "con la antorcha")) and "antorcha" not in inventario:
            return {
                "analisis_inventario_y_entorno": "El héroe aún no tiene la antorcha en su inventario.",
                "accion_valida": False,
                "requiere_tirada": False,
                "dificultad": 0,
            }
        if any(w in accion for w in ("como la comida", "uso la comida", "doy comida", "ofrezco comida", "darle comida")) and "comida" not in inventario:
            return {
                "analisis_inventario_y_entorno": "El héroe no tiene comida en su inventario todavía.",
                "accion_valida": False,
                "requiere_tirada": False,
                "dificultad": 0,
            }

        # Huida / abandono de misión siempre válido y trivial
        if any(w in accion for w in ("huir", "huyo", "escapar", "escapo", "abandonar", "abandono", "rendirme", "me rindo", "salir de la cueva", "volver al bosque")):
            return {
                "analisis_inventario_y_entorno": "El jugador decide abandonar la misión y huir al exterior; siempre está permitido.",
                "accion_valida": True,
                "requiere_tirada": False,
                "dificultad": 0,
            }

        # Restricción estricta de puerta a sala_osgo
        pide_sala_osgo = any(w in accion for w in ("sala_osgo", "sala de osgo", "sala del jefe", "trono", "rescatar a la princesa", "ir con osgo", "entrar a la sala", "entro a la sala"))
        avanza_desde_puerta = ubicacion == "puerta_goblins" and any(w in accion for w in ("avanzar", "avanzo", "entrar", "entro", "cruzar", "cruzo", "abrir la puerta", "abro la puerta", "seguir adelante", "sigo adelante", "pasar la puerta", "paso la puerta"))
        if (pide_sala_osgo or avanza_desde_puerta) and "llave_templo" not in inventario:
            return {
                "analisis_inventario_y_entorno": "Para acceder a sala_osgo el héroe necesita obligatoriamente 'llave_templo' en su inventario.",
                "accion_valida": False,
                "requiere_tirada": False,
                "dificultad": 0,
            }

        # Validar ataques contra enemigos ausentes
        es_ataque = any(w in accion for w in ("atacar", "ataco", "golpear", "golpeo", "matar", "mato", "luchar", "pelear", "espadazo", "cortar", "embestir", "herir"))
        if es_ataque:
            if "osgo" in accion and "osgo" not in personajes:
                return {
                    "analisis_inventario_y_entorno": "Osgo no se encuentra presente en esta sala.",
                    "accion_valida": False,
                    "requiere_tirada": False,
                    "dificultad": 0,
                }
            if "goblin" in accion and "goblin" not in personajes:
                return {
                    "analisis_inventario_y_entorno": "No hay goblins en esta sala.",
                    "accion_valida": False,
                    "requiere_tirada": False,
                    "dificultad": 0,
                }
            if "princesa" in accion and "princesa" not in personajes:
                return {
                    "analisis_inventario_y_entorno": "La princesa no está en esta sala.",
                    "accion_valida": False,
                    "requiere_tirada": False,
                    "dificultad": 0,
                }
            dificultad = 15 if ("osgo" in personajes and ubicacion == "sala_osgo") else 10
            return {
                "analisis_inventario_y_entorno": f"El héroe realiza un ataque físico en '{ubicacion}' usando su equipamiento disponible.",
                "accion_valida": True,
                "requiere_tirada": True,
                "dificultad": dificultad,
            }

        # Alianza / traición
        if any(w in accion for w in ("aliar", "alio", "unirme", "me uno", "arrodillar", "arrodillo", "trato con", "servir a", "sirvo a")):
            if ubicacion in ("puerta_goblins", "sala_osgo"):
                return {
                    "analisis_inventario_y_entorno": "El héroe propone una alianza con las fuerzas de la cueva.",
                    "accion_valida": True,
                    "requiere_tirada": False,
                    "dificultad": 0,
                }

        # Acciones verbales de influencia o riesgo (mentir, persuadir, distraer, sigilo, forzar, robar)
        es_influencia = any(w in accion for w in ("mentir", "miento", "enganar", "engano", "persuadir", "persuado", "convencer", "intimidar", "intimido", "amenazar", "sobornar", "negociar", "distraer", "distraigo", "dar comida", "ofrecer comida"))
        es_riesgo = any(w in accion for w in ("sigilo", "esconder", "robar", "robo", "esquivar", "forzar", "fuerzo", "saltar", "trepar", "empujar", "desatar", "liberar"))
        toma_llave_con_goblins = ("llave" in accion) and ubicacion == "puerta_goblins" and estados_pj.get("goblin") != "muerto" and "llave_templo" not in inventario

        if es_influencia or es_riesgo or toma_llave_con_goblins:
            if "comida" in accion and "comida" in inventario and ubicacion == "puerta_goblins":
                dif = 5
            elif ubicacion == "sala_osgo":
                dif = 15
            else:
                dif = 10
            return {
                "analisis_inventario_y_entorno": f"La acción implica riesgo o persuasión sobre NPCs en '{ubicacion}'.",
                "accion_valida": True,
                "requiere_tirada": True,
                "dificultad": dif,
            }

        # Recoger objetos o moverse libremente o inspeccionar -> válido sin tirada
        if any(w in accion for w in ("recoger", "recojo", "tomar", "tomo", "agarrar", "agarro", "levantar", "coger")):
            if any(obj in accion for obj in ("comida", "antorcha", "llave")) or objetos_suelo:
                return {
                    "analisis_inventario_y_entorno": "El héroe recoge un objeto accesible del entorno actual.",
                    "accion_valida": True,
                    "requiere_tirada": False,
                    "dificultad": 0,
                }

        return {
            "analisis_inventario_y_entorno": "Acción exploratoria, de desplazamiento válido o diálogo casual sin riesgo inmediato.",
            "accion_valida": True,
            "requiere_tirada": False,
            "dificultad": 0,
        }

    # --------------------------------------------------
    # 2. ORQUESTADOR DE ESTADO
    # --------------------------------------------------
    def _orquestar(self, prompt: str) -> dict:
        estado = _extraer_json_bloque(prompt, "estado_previo")
        accion_raw = _extraer_bloque(prompt, "accion_jugador")
        accion = _normalizar(accion_raw)
        resultado_d20 = _normalizar(_extraer_bloque(prompt, "resultado_accion"))

        ubicacion = estado.get("ubicacion", "entrada_cueva")
        inventario = [_normalizar(x) for x in estado.get("objetos_heroe", [])]
        estados_pj = estado.get("estados_personajes", {})
        personajes = estado.get("personajes_presentes", [])

        vida = {
            "heroe": "Sin cambios",
            "companero": "Sin cambios",
            "goblin": "Sin cambios",
            "princesa": "Sin cambios",
            "osgo": "Sin cambios",
        }
        objeto = {"heroe": "Sin cambios", "name_obj": ""}
        sala = "Sin cambios"
        npc_habla = False

        exito = resultado_d20 in ("exito", "critico")

        # Movimiento entre salas
        if exito:
            if ubicacion == "entrada_cueva" and any(w in accion for w in ("avanzar", "avanzo", "entrar", "entro", "puerta", "cueva", "adelante", "explorar adentro", "ir hacia", "voy hacia", "cruzar", "cruzo", "seguir", "sigo")):
                sala = "puerta_goblins"
                npc_habla = True
            elif ubicacion == "puerta_goblins":
                if any(w in accion for w in ("volver", "vuelvo", "retroceder", "retrocedo", "entrada", "atras")):
                    sala = "entrada_cueva"
                elif ("llave_templo" in inventario) and any(w in accion for w in ("avanzar", "avanzo", "entrar", "entro", "abrir", "abro", "cruzar", "cruzo", "sala", "osgo", "trono", "adelante", "seguir", "sigo")):
                    sala = "sala_osgo"
                    npc_habla = True
            elif ubicacion == "sala_osgo" and any(w in accion for w in ("volver", "vuelvo", "retroceder", "retrocedo", "atras", "puerta_goblins")):
                sala = "puerta_goblins"

        # Objetos
        if ubicacion == "entrada_cueva":
            if "comida" in accion and "comida" not in inventario and any(w in accion for w in ("recoger", "recojo", "tomar", "tomo", "agarrar", "agarro", "guardar", "coger")):
                objeto = {"heroe": "obtiene", "name_obj": "comida"}
            elif "antorcha" in accion and "antorcha" not in inventario and any(w in accion for w in ("recoger", "recojo", "tomar", "tomo", "agarrar", "agarro", "guardar", "coger")):
                objeto = {"heroe": "obtiene", "name_obj": "antorcha"}

        if ("comer" in accion or re.search(r"\bcomo\b", accion)) and "comida" in accion:
            if "comida" in inventario:
                objeto = {"heroe": "pierde", "name_obj": "comida"}
                if estados_pj.get("heroe") in ("herido", "gravemente_herido"):
                    vida["heroe"] = "se cura"

        # Combate / daño y obtención de llave_templo en puerta_goblins
        es_ataque = any(w in accion for w in ("atacar", "ataco", "golpear", "golpeo", "matar", "mato", "luchar", "pelear", "espadazo", "cortar", "embestir", "herir"))
        if es_ataque:
            if ubicacion == "puerta_goblins":
                if exito:
                    vida["goblin"] = "daño"
                    if "llave_templo" not in inventario and (estados_pj.get("goblin") == "gravemente_herido" or resultado_d20 == "critico"):
                        objeto = {"heroe": "obtiene", "name_obj": "llave_templo"}
                    npc_habla = True
                else:
                    vida["heroe"] = "daño"
                    npc_habla = True
            elif ubicacion == "sala_osgo":
                if "princesa" in accion and "osgo" not in accion:
                    if exito:
                        vida["princesa"] = "daño"
                    else:
                        vida["heroe"] = "daño"
                else:
                    if exito:
                        vida["osgo"] = "daño"
                    else:
                        vida["heroe"] = "daño"
                npc_habla = True
        elif ubicacion == "puerta_goblins" and exito:
            # Obtener llave por persuasión, comida, robo, distracción o recogida con goblin vencido
            if any(w in accion for w in ("llave", "comida", "distraer", "distraigo", "mentir", "miento", "persuadir", "persuado", "engano", "enganar", "robar", "robo", "sobornar")):
                if "llave_templo" not in inventario:
                    objeto = {"heroe": "obtiene", "name_obj": "llave_templo"}
                if "comida" in accion and "comida" in inventario:
                    # Priorizar llave si no la tenía, o si ya la tenía consumir comida
                    pass
                npc_habla = True
        elif ubicacion == "puerta_goblins" and not exito:
            if resultado_d20 == "pifia":
                vida["heroe"] = "daño"
            npc_habla = True
        elif ubicacion == "sala_osgo" and not exito:
            vida["heroe"] = "daño"
            npc_habla = True

        # Si hay diálogo explícito o presencia de compañero/NPC al hablar
        if any(w in accion for w in ("hablar", "hablo", "preguntar", "pregunto", "decir", "digo", "aelar", "princesa", "osgo", "goblin", "mirar", "observar", "inspeccionar")):
            if any(p != "heroe" for p in personajes):
                npc_habla = True

        resumen = self._resumir_accion(accion_raw)

        return {
            "vida": vida,
            "objeto": objeto,
            "sala": sala,
            "npc_habla": npc_habla,
            "accion_Jugador": resumen,
        }

    def _resumir_accion(self, accion_raw: str) -> str:
        palabras = [p for p in accion_raw.strip().split() if p]
        if not palabras:
            return "Accion del heroe"
        return " ".join(palabras[:4])

    # --------------------------------------------------
    # 3. NARRADOR & EPÍLOGO
    # --------------------------------------------------
    def _narrar_turno(self, prompt: str) -> str:
        estado = _extraer_json_bloque(prompt, "estado_actual")
        accion_raw = _extraer_bloque(prompt, "accion_del_jugador")
        accion = _normalizar(accion_raw)
        resultado = _normalizar(_extraer_bloque(prompt, "resultado_accion"))
        transicion = _extraer_bloque(prompt, "transicion_sala")

        ubicacion = estado.get("ubicacion", "entrada_cueva")
        inventario = estado.get("objetos_heroe", [])
        estados_pj = estado.get("estados_personajes", {})

        # Casos especiales de final inmediato
        if any(w in accion for w in ("huir", "huyo", "escapar", "escapo", "abandonar", "abandono", "rendirme", "me rindo", "salir de la cueva", "volver al bosque")):
            return (
                "Das media vuelta dejando atrás las antorchas y el eco húmedo de la caverna. "
                "Decides huir hacia el bosque exterior para salvar tu vida y abandonar la misión. "
                "Aelar te observa en silencio y murmura: \"No era el destino que esperaba, pero al menos seguimos vivos\"."
            )

        if any(w in accion for w in ("aliar", "alio", "unirme", "me uno", "arrodillar", "arrodillo", "trato con", "servir a", "sirvo a")) and ubicacion in ("puerta_goblins", "sala_osgo"):
            if ubicacion == "sala_osgo":
                return (
                    "Bajas tu arma ante el trono de huesos y ofreces tu lealtad a Osgo y a su horda. "
                    "El enorme orco suelta una carcajada grave y responde: \"Sabia elección, humano. Ahora sirves a la cueva\"."
                )
            return (
                "Envainas la espada y propones un trato para unirte a los goblins y servir a Osgo. "
                "Uno de los goblins sonríe mostrando dientes afilados y dice: \"¡Humano listo! Ven con nosotros ante el jefe\"."
            )

        if transicion:
            if ubicacion == "puerta_goblins":
                return (
                    "Avanzas por el corredor rocoso hasta llegar ante una enorme puerta roja custodiada por goblins hambrientos. "
                    "Entre las sombras reluce la llave del templo colgada junto al marco. "
                    "Un goblin olfatea el aire y gruñe: \"¿Quién anda ahí? ¡No pasarán sin permiso!\"."
                )
            if ubicacion == "sala_osgo":
                return (
                    "Giras la llave del templo en la cerradura y las pesadas hojas se abren revelando el salón del trono de huesos. "
                    "Osgo empuña su enorme martillo de guerra mientras la princesa aguarda encadenada al fondo. "
                    "Osgo ruge con furia: \"¡Nadie sale vivo de mi salón!\"."
                )

        if estados_pj.get("heroe") == "muerto":
            return (
                f"Intentas '{accion_raw}', pero el golpe enemigo supera tus defensas y el héroe cae sin vida sobre la piedra fría. "
                "Aelar grita desesperado: \"¡No! ¡Levántate, por favor!\"."
            )

        if estados_pj.get("princesa") == "muerto":
            return (
                "El impacto alcanza trágicamente a la princesa, que se desploma sin vida ante la mirada atónita de todos. "
                "Aelar exclama horrorizado: \"¡¿Qué has hecho?! ¡La princesa ha muerto!\"."
            )

        if ubicacion == "sala_osgo" and estados_pj.get("osgo") == "muerto":
            return (
                "Con un último golpe certero, Osgo se derrumba estrepitosamente junto a su trono de huesos. "
                "Corres a liberar las cadenas y la princesa ha sido rescatada sana y salva. "
                "La princesa te abraza emocionada y dice: \"¡Gracias, valiente guerrero, me has salvado!\"."
            )

        # Narración estándar por resultado d20 y sala
        prefijo_resultado = {
            "critico": "¡Éxito crítico espectacular!",
            "exito": "Logras ejecutar la acción con precisión.",
            "fracaso": "Tu intento falla en el momento decisivo.",
            "pifia": "¡Pifia catastrófica! Todo sale de la peor manera posible.",
        }.get(resultado, "Ejecutas tu acción.")

        tiene_llave_reciente = (
            "llave_templo" in inventario
            and (
                "llave" in accion
                or (ubicacion == "puerta_goblins" and resultado in ("exito", "critico"))
            )
        )
        detalle_llave = " Aseguras la 'llave_templo' en tu poder." if tiene_llave_reciente else ""

        if ubicacion == "entrada_cueva":
            dialogo = "Aelar ajusta su arco y dice: \"Mantente alerta, los goblins vigilan más adelante\"."
        elif ubicacion == "puerta_goblins":
            if resultado in ("exito", "critico"):
                dialogo = "El goblin retrocede intimidado y chilla: \"¡Agh, maldito humano, retrocedan!\"."
            else:
                dialogo = "El goblin se burla mostrando sus garras y grita: \"¡Ja! ¡No podrás vencernos tan fácil!\"."
        else:
            if resultado in ("exito", "critico"):
                dialogo = "La princesa observa la escena con esperanza y susurra: \"¡Sigue así, ya casi lo logras!\"."
            else:
                dialogo = "Osgo golpea el suelo con su martillo y brama: \"¡Tu espada no es rival para mí!\"."

        return f"{prefijo_resultado} Respecto a '{accion_raw}', la escena evoluciona en '{ubicacion}'.{detalle_llave} {dialogo}"

    def _narrar_final(self, prompt: str) -> str:
        estado = _extraer_json_bloque(prompt, "estado_actual")
        final = estado.get("final", "sin_final")

        epilogos = {
            "rescate princesa": (
                "Con Osgo derrotado en su propio salón, liberas a la princesa de sus cadenas y emprendes el regreso junto a Aelar. "
                "El reino entero celebra vuestro regreso con honores, cantos y una generosa recompensa real."
            ),
            "muerte heroe": (
                "La oscuridad de la cueva reclama al valiente guerrero antes de poder completar su juramento. "
                "Tu espada queda tendida junto al polvo de antiguos aventureros mientras la leyenda termina en silencio."
            ),
            "Escape": (
                "Decides priorizar tu supervivencia y cruzas el bosque de regreso al mundo exterior, dejando atrás los secretos de la cueva. "
                "Sobrevives herido pero entero, aunque nunca sabrás qué destino aguardaba en las profundidades."
            ),
            "Alianza goblin": (
                "Sellando un pacto oscuro con los goblins y su líder, das la espalda a la corona y abrazas una nueva vida en la sombra. "
                "La cueva gana un poderoso aliado y el reino tiembla ante la traición consumada."
            ),
            "muerte princesa": (
                "El silencio cae como una losa sobre el salón cuando la princesa deja de respirar. "
                "Sin esperanza ni victoria posible, la misión concluye en la más profunda tragedia."
            ),
        }
        return epilogos.get(final, "La aventura concluye y el destino queda sellado para siempre.")

    # --------------------------------------------------
    # 4. DIALOGADOR
    # --------------------------------------------------
    def _dialogar(self, prompt: str) -> dict:
        narracion = _extraer_bloque(prompt, "narracion_original")
        presentes_match = re.search(r"Personajes físicamente presentes en la escena:\s*\[(.*?)\]", prompt)
        presentes = []
        if presentes_match:
            presentes = [p.strip().lower() for p in presentes_match.group(1).split(",") if p.strip()]

        citas = re.findall(r'"([^"]+)"', narracion)
        if not citas or not presentes:
            return {
                "narracion_analisis": "No se detectó diálogo directo de un NPC presente.",
                "Personaje": None,
                "Emocion": None,
                "dialogo": None,
            }

        dialogo = citas[0].strip()
        nar_norm = _normalizar(narracion)

        personaje = None
        if "princesa" in presentes and "princesa" in nar_norm:
            personaje = "princesa"
        elif "osgo" in presentes and "osgo" in nar_norm:
            personaje = "osgo"
        elif "goblin" in presentes and "goblin" in nar_norm:
            personaje = "goblin"
        elif "companero" in presentes and ("aelar" in nar_norm or "companero" in nar_norm):
            personaje = "companero"
        else:
            for cand in ("princesa", "osgo", "goblin", "companero"):
                if cand in presentes:
                    personaje = cand
                    break

        emocion = "neutral"
        if any(w in nar_norm for w in ("furia", "brama", "ruge", "maldito", "enoj")):
            emocion = "enojado"
        elif any(w in nar_norm for w in ("emocionada", "gracias", "sonrie", "feliz")):
            emocion = "feliz"
        elif any(w in nar_norm for w in ("desesperado", "triste", "horrorizado")):
            emocion = "triste"
        elif any(w in nar_norm for w in ("retrocede", "chilla", "asust")):
            emocion = "asustado"

        return {
            "narracion_analisis": f"Diálogo directo atribuido a {personaje}.",
            "Personaje": personaje,
            "Emocion": emocion,
            "dialogo": dialogo,
        }

    # --------------------------------------------------
    # 5. VERIFICADOR DE FINALES
    # --------------------------------------------------
    def _verificar_final(self, prompt: str) -> dict:
        ctx = _extraer_json_bloque(prompt, "contexto_actual")
        estado = ctx.get("estado_partida", {})
        narracion = _normalizar(ctx.get("narracion", ""))
        estados_pj = estado.get("estados_personajes", {})
        ubicacion = estado.get("ubicacion", "")

        if estados_pj.get("heroe") == "muerto" or "heroe cae sin vida" in narracion:
            return {"razonamiento": "El héroe ha muerto.", "final": "muerte heroe"}

        if estados_pj.get("princesa") == "muerto" or "princesa ha muerto" in narracion:
            return {"razonamiento": "La princesa ha fallecido.", "final": "muerte princesa"}

        if any(w in narracion for w in ("huir hacia el bosque", "abandonar la mision", "dejas atras la cueva")):
            return {"razonamiento": "El héroe escapó y abandonó la misión.", "final": "Escape"}

        if any(w in narracion for w in ("ofreces tu lealtad", "unirte a los goblins", "sirves a la cueva", "servir a osgo")):
            return {"razonamiento": "El héroe se alió con los goblins / Osgo.", "final": "Alianza goblin"}

        if ubicacion == "sala_osgo" and estados_pj.get("osgo") == "muerto" and estados_pj.get("princesa") != "muerto":
            return {"razonamiento": "Osgo fue derrotado y la princesa sobrevivió en sala_osgo.", "final": "rescate princesa"}

        return {"razonamiento": "La campaña continúa en curso.", "final": "sin_final"}
