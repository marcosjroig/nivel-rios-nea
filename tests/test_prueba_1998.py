"""La prueba hacia atrás (data/prueba_1998.json): que esté completa y que no mezcle lo que no se puede mezclar."""
import json
from pathlib import Path

import pytest

D = json.loads((Path(__file__).resolve().parent.parent / "data" / "prueba_1998.json").read_text("utf-8"))["cities"]


@pytest.mark.parametrize("ciudad", D)
def test_nada_del_futuro(ciudad):
    """Con todo lo posterior a ese día borrado, la cuenta dio lo mismo."""
    assert D[ciudad]["future_check_m"] < 1e-6


def test_formosa_no_tiene_1998_y_se_dice():
    assert not {"1998", "1982-83", "1992"} & set(D["formosa"]["groups"])
    assert D["formosa"]["not_tested"]["1998"] == 181


@pytest.mark.parametrize("ciudad", D)
def test_mismos_dias_y_ganador_bien_puesto(ciudad):
    for g in D[ciudad]["groups"].values():
        for k, v in g["typical"].items():
            assert v["days"] == g["simplest"][k]["days"] and g["fallen"].get(k, v)["days"] <= v["days"]  # de los últimos días todavía no se sabe la lluvia que cayó
            rival = min(v["same_as_today_cm"], v["same_pace_cm"])
            if v["verdict"] == "wins":
                assert v["error_cm"] <= rival and v["seasons_won"] >= 2 / 3 * v["seasons"]
            assert abs(v["worst_cm"]) >= v["error_8_of_10_cm"] - 1


def test_una_crecida_es_un_solo_caso():
    for c in D.values():
        for g in ("1998", "1992", "1982-83", "2015-16", "this_flood", "low_river_2026"):
            assert all(v["seasons"] == 1 for v in c["groups"].get(g, {}).get("typical", {}).values())


def test_los_rivales_dan_lo_que_midio_aparte_el_analista():
    """Corrientes, febrero a julio de 1998: 'igual que hoy' y 'sigue al ritmo de 3 días', en cm."""
    v = D["corrientes"]["groups"]["1998"]["typical"]
    for k, igual, ritmo in (("1", 7, 4), ("3", 19, 15), ("7", 39, 42), ("14", 62, 86), ("30", 115, 178)):
        assert abs(v[k]["same_as_today_cm"] - igual) <= 1 and abs(v[k]["same_pace_cm"] - ritmo) <= 2


def test_la_primera_version_no_se_inventa_antes_de_2006():
    for c in D.values():
        assert c["first_version"]["not_comparable"] == ["1982-83", "1992", "1998"]
        assert not {"1998", "1992", "1982-83"} & set(c["first_version"]["groups"])
