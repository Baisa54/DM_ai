from modelo.ai.DemoAIClient import DemoAIClient
from modelo.clases.Campania import Campania


def _jugar_turno(campania, accion, forzar_resultado=None):
    campania.recibir_accion_jugador(accion)
    arbitraje = campania.arbitrar_accion_jugador()
    if not arbitraje["accion_valida"]:
        return {"arbitraje": arbitraje, "turno": None}

    if arbitraje["requiere_tirada"]:
        if forzar_resultado is not None:
            campania.get_contexto().set_resultado_d20(forzar_resultado)
        else:
            campania.resolver_tirada()
    else:
        campania.no_requiere_tirada()

    turno = campania.resolver_turno_post_tirada()
    return {"arbitraje": arbitraje, "turno": turno}


def test_demo_rechaza_accion_imposible_y_sala_osgo_sin_llave():
    campania = Campania(cliente=DemoAIClient())

    res_laser = _jugar_turno(campania, "disparo un rayo láser")
    assert res_laser["arbitraje"]["accion_valida"] is False

    res_osgo = _jugar_turno(campania, "entro a la sala de osgo")
    assert res_osgo["arbitraje"]["accion_valida"] is False


def test_demo_campania_completa_rescate_princesa():
    campania = Campania(cliente=DemoAIClient())

    # 1. Recoger comida en entrada_cueva
    r1 = _jugar_turno(campania, "recojo la comida")
    assert r1["arbitraje"]["requiere_tirada"] is False
    assert "comida" in campania.estado.objetos_heroe

    # 2. Avanzar a puerta_goblins
    r2 = _jugar_turno(campania, "avanzo hacia la cueva")
    assert campania.estado.get_ubicacion() == "puerta_goblins"

    # 3. Intentar pasar sin llave -> rechazado
    r3 = _jugar_turno(campania, "abro la puerta y entro a la sala")
    assert r3["arbitraje"]["accion_valida"] is False

    # 4. Distraer/persuadir a los goblins con tirada exitosa para obtener llave_templo
    r4 = _jugar_turno(campania, "les doy comida y los persuado para tomar la llave", forzar_resultado="exito")
    assert r4["arbitraje"]["requiere_tirada"] is True
    assert "llave_templo" in campania.estado.objetos_heroe
    assert campania.get_mensaje().hay_dialogo_npc() is True

    # 5. Entrar a sala_osgo con llave_templo
    r5 = _jugar_turno(campania, "abro la puerta con la llave y entro a la sala de osgo")
    assert campania.estado.get_ubicacion() == "sala_osgo"

    # 6. Derrotar a Osgo en combate (normal -> herido -> gravemente_herido -> muerto)
    _jugar_turno(campania, "ataco a osgo con mi espada", forzar_resultado="exito")
    _jugar_turno(campania, "ataco a osgo con mi espada", forzar_resultado="exito")
    r_final = _jugar_turno(campania, "ataco a osgo con mi espada", forzar_resultado="critico")

    assert campania.estado.get_estado_personaje("osgo") == "muerto"
    assert r_final["turno"]["final"] == "rescate princesa"

    campania.narracion_final()
    assert "princesa" in campania.obtener_mensaje_vista()["narracion"].lower()


def test_demo_final_escape_y_alianza_goblin():
    campania_escape = Campania(cliente=DemoAIClient())
    r_esc = _jugar_turno(campania_escape, "decido huir de la cueva hacia el bosque")
    assert r_esc["turno"]["final"] == "Escape"
    campania_escape.narracion_final()
    assert "sobrevives" in campania_escape.obtener_mensaje_vista()["narracion"].lower()

    campania_alianza = Campania(cliente=DemoAIClient())
    _jugar_turno(campania_alianza, "avanzo a la puerta de los goblins")
    r_ali = _jugar_turno(campania_alianza, "me arrodillo para aliarme con los goblins")
    assert r_ali["turno"]["final"] == "Alianza goblin"
    campania_alianza.narracion_final()
    assert "pacto" in campania_alianza.obtener_mensaje_vista()["narracion"].lower()
