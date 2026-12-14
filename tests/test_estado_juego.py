from modelo.clases.Estadojuego import EstadoJuego
from modelo.tools.gen_state import gen_state


def test_gen_state_inicial():
    estado = gen_state()
    assert estado.get_ubicacion() == "entrada_cueva"
    assert estado.personajes_presentes == ["companero"]
    assert "heroe" not in estado.personajes_presentes
    assert estado.objetos_heroe == ["espada"]
    assert estado.get_final() is None
    assert estado.get_estado_personaje("heroe") == "normal"


def test_set_ubicacion_excluye_heroe_y_evita_duplicados_visuales():
    estado = gen_state()
    estado.set_ubicacion("puerta_goblins")
    assert "heroe" not in estado.personajes_presentes
    assert set(estado.personajes_presentes) == {"companero", "goblin"}

    imagenes_escena = estado.obtener_imagenes_escena()
    heroes = [desc for desc in imagenes_escena if desc.startswith("Character: heroe,")]
    assert len(heroes) == 1


def test_ventana_deslizante_eventos_y_decisiones():
    estado = EstadoJuego()
    for i in range(7):
        estado.agregar_evento(f"evento_{i}")
        estado.agregar_decision(f"decision_{i}")

    assert estado.eventos == [f"evento_{i}" for i in range(2, 7)]
    assert estado.decisiones == [f"decision_{i}" for i in range(2, 7)]


def test_inventario_sin_duplicados_y_serializacion():
    estado = gen_state()
    estado.agregar_objeto_heroe("comida")
    estado.agregar_objeto_heroe("comida")
    assert estado.objetos_heroe == ["espada", "comida"]

    estado.quitar_objeto_heroe("comida")
    estado.quitar_objeto_heroe("inexistente")
    assert estado.objetos_heroe == ["espada"]

    data = estado.to_dict()
    assert set(data.keys()) == {
        "ubicacion",
        "eventos",
        "decisiones",
        "personajes_presentes",
        "estados_personajes",
        "objetos_heroe",
        "final",
    }
