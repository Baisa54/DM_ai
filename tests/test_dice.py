from modelo.tools.dice import tirar_d20, verificar_tirada


def test_tirar_d20_en_rango():
    valores = [tirar_d20() for _ in range(100)]
    assert all(1 <= v <= 20 for v in valores)


def test_verificar_tirada_pifia():
    res = verificar_tirada(1, 0)
    assert res == {"exito": False, "tipo": "pifia"}


def test_verificar_tirada_critico():
    res = verificar_tirada(20, 25)
    assert res == {"exito": True, "tipo": "critico"}


def test_verificar_tirada_umbral_exacto_y_fracaso():
    assert verificar_tirada(10, 10) == {"exito": True, "tipo": "normal"}
    assert verificar_tirada(15, 10) == {"exito": True, "tipo": "normal"}
    assert verificar_tirada(9, 10) == {"exito": False, "tipo": "normal"}
