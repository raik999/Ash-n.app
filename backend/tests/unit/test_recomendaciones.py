import pytest

from services.feed_service import (
    BONO_AGRADO,
    intercalar,
    pesos_relativos,
    puntaje,
)
from services.popularity_service import parejas

def test_las_parejas_salen_ordenadas_y_sin_repetir():
    assert parejas([7, 3, 5]) == [(3, 5), (3, 7), (5, 7)]

def test_un_tag_repetido_no_forma_pareja_consigo_mismo():
    assert parejas([4, 4]) == []

@pytest.mark.parametrize("tags", [[], [9]])
def test_con_menos_de_dos_tags_no_hay_parejas(tags):
    assert parejas(tags) == []

def test_cuatro_tags_forman_seis_parejas():
    assert len(parejas([1, 2, 3, 4])) == 6

def test_una_cuenta_sin_puntos_no_tiene_favoritos():
    assert pesos_relativos({}, total_tags=12) == {}

def test_el_primer_like_ya_vuelve_favorito_a_su_tag():
    pesos = pesos_relativos({5: 3}, total_tags=12)

    assert set(pesos) == {5}
    assert pesos[5] == pytest.approx(3 - 3 / 12)

def test_un_tag_por_debajo_del_promedio_no_cuenta_como_favorito():
    pesos = pesos_relativos({1: 30, 2: 27, 3: 3}, total_tags=20)

    assert pesos[1] == pytest.approx(27)
    assert pesos[2] == pytest.approx(24)
    assert 3 not in pesos

def test_si_todos_los_tags_tienen_lo_mismo_ninguno_destaca():
    pesos = pesos_relativos({tag: 5 for tag in range(1, 13)}, total_tags=12)

    assert pesos == {}

def test_sin_tags_en_el_catalogo_no_hay_pesos():
    assert pesos_relativos({1: 10}, total_tags=0) == {}

def test_una_publicacion_sin_nada_en_comun_no_suma():
    assert puntaje([1, 2], [3], False, pesos={9: 10.0}, pesos_parejas={}) == 0

def test_un_tag_favorito_suma_su_peso():
    assert puntaje([1], [], False, pesos={1: 4.0}, pesos_parejas={}) == pytest.approx(4.0)

def test_mas_tags_no_ganan_solo_por_ser_mas():
    pocos = puntaje([1], [], False, pesos={1: 4.0}, pesos_parejas={})
    muchos = puntaje([1, 2, 3, 4], [], False, pesos={1: 4.0}, pesos_parejas={})

    assert muchos < pocos

def test_la_pareja_favorita_suma_ademas_de_sus_tags():
    sin_pareja = puntaje([1, 2], [], False, pesos={1: 2.0, 2: 2.0}, pesos_parejas={})
    con_pareja = puntaje(
        [1, 2], [], False, pesos={1: 2.0, 2: 2.0}, pesos_parejas={(1, 2): 6}
    )

    assert con_pareja > sin_pareja

def test_los_tags_del_autor_tambien_cuentan_pero_menos():
    por_publicacion = puntaje([1], [], False, pesos={1: 4.0}, pesos_parejas={})
    por_autor = puntaje([], [1], False, pesos={1: 4.0}, pesos_parejas={})

    assert 0 < por_autor < por_publicacion

def test_un_usuario_de_tu_agrado_recibe_el_bono():
    valor = puntaje([], [], True, pesos={}, pesos_parejas={})

    assert valor == pytest.approx(BONO_AGRADO)

def test_de_cada_cuatro_una_es_de_exploracion():
    afines = ["A1", "A2", "A3", "A4", "A5", "A6"]
    exploracion = ["e1", "e2"]

    assert intercalar(afines, exploracion, cantidad=8, cada=4) == [
        "A1", "A2", "A3", "e1", "A4", "A5", "A6", "e2",
    ]

def test_sin_gustos_todo_sale_de_exploracion_en_orden():
    assert intercalar([], ["e1", "e2", "e3"], cantidad=10) == ["e1", "e2", "e3"]

def test_si_falta_exploracion_se_sigue_con_afines():
    assert intercalar(["A1", "A2", "A3", "A4", "A5"], [], cantidad=5) == [
        "A1", "A2", "A3", "A4", "A5",
    ]

def test_si_se_acaban_las_afines_se_rellena_con_exploracion():
    assert intercalar(["A1"], ["e1", "e2", "e3"], cantidad=4) == ["A1", "e1", "e2", "e3"]

def test_nunca_devuelve_mas_de_lo_pedido():
    assert len(intercalar(list(range(50)), list(range(50)), cantidad=12)) == 12
