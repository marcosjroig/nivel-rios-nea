"""La fecha estimada: caminos simulados, chance por día y puntaje de Brier (scripts/fechas.py, scripts/medir_fechas.py)."""
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import certeza as ce  # noqa: E402
import fechas  # noqa: E402
from estado import construir  # noqa: E402
from reglas import REGLAS  # noqa: E402

CAL = json.loads((RAIZ / "data/calibracion.json").read_text("utf-8"))
HOY = date(2026, 12, 28)


def estado(archivo="insumos_cuenta.json"):
    return construir(json.loads((RAIZ / "tests" / archivo).read_text("utf-8")), CAL, datetime.fromisoformat("2026-12-29T07:00:00-03:00"))


@pytest.fixture(scope="module")
def ciudades():
    return [c for f in ("insumos_cuenta.json", "insumos_prueba.json") for c in estado(f)["cities"] if not c["fall"]["stable"]]


def test_la_chance_es_la_parte_de_los_caminos_que_ya_cruzaron():
    camino = [8.0, 8.0, 7.5, 7.0, 6.5]  # baja medio metro por día desde el día 1
    errs = [(1, [0] * 5), (1, [0, 1, 1, 1, 1]), (2, [0, -1, -1, -1, -1])]
    assert fechas.chances(camino, 1, 7.0, errs) == [0, .5, .5, .75, .75]
    assert fechas.chances(camino, 3, 7.0, errs)[:3] == [0, 0, 0]  # antes del punto más alto no cuenta


def test_la_fecha_es_la_mitad_y_el_rango_va_de_1_a_9_de_cada_10():
    ch = [min(1, d / 100) for d in range(121)]
    assert fechas.estimar(ch, None)[:3] == (50, 10, 90)
    assert fechas.estimar(ch, 12)[:3] == (12, 10, 90)  # si la curva dibujada la cruza, es ese día
    assert fechas.estimar(ch, 5)[:3] == (5, 5, 90)  # el rango siempre contiene la fecha
    rapida = [min(1, d / 40) for d in range(121)]
    assert fechas.estimar(rapida, None)[0] == 31  # la curva no la cruza: no cae dentro del dibujo
    assert fechas.estimar([d / 300 for d in range(121)], None)[0] is None


def test_la_marca_nunca_va_antes_que_el_metro_si_esta_mas_abajo():
    ch = [min(1, d / 40) for d in range(121)]
    metro = fechas.estimar(ch, None)
    marca = fechas.estimar([min(1, d / 60) for d in range(121)], None, metro)
    assert metro[0] == 31 and marca[0] == 41  # diez días de diferencia entre las dos chances, y se respetan


def test_sin_la_mitad_no_hay_fecha_y_se_dice_despues_de():
    ch = [d / 400 for d in range(121)]
    b = fechas.bloque(HOY, ch, fechas.estimar(ch, None), (None, None, False))
    assert b == {"date": None, "from": (HOY + timedelta(days=120)).isoformat(), "to": None, "sure": "chance de que pase antes: 3 de cada 10"}


def test_dice_cuanto_acerto_y_si_es_poco_segura():
    ch = [min(1, d / 100) for d in range(121)]
    s = lambda *x: fechas.bloque(HOY, ch, fechas.estimar(ch, None), x)["sure"]  # noqa: E731
    assert s(8, "all", False) == "acertó 8 de cada 10"
    assert s(5, "strong_nino", True) == "poco segura: acertó 5 de cada 10, suele bajar más tarde"
    assert "sin medir" in s(None, None, False)


def test_todas_las_ciudades_traen_su_fecha(ciudades):
    for c in ciudades:
        f = c["fall"]
        for k in ("minus_1m", "below_evac"):
            if not f[k]:
                continue
            e = f[k]["estimate"]
            if e is None:  # solo con el río tan bajo que no se probó
                assert f["certainty"]["reason"] == "bajo"
                continue
            assert set(e) == {"date", "from", "to", "sure"} and "%" not in e["sure"] and len(e["sure"]) <= 70  # entra en el celular
            if e["date"]:
                assert f["peak"]["from"] <= e["from"] <= e["date"] <= (e["to"] or "9999")
                fin = c["own"]["points"][-1]["date"]
                assert e["date"] == f[k]["mid"] if f[k]["mid"] else e["date"] > fin  # la tarjeta y la curva dicen lo mismo
            assert not f[k]["early"] or e["from"] == f[k]["early"]
            if f["certainty"]["reason"] in ("alto", "vecino"):
                assert "no hay con qué comprobarla" in e["sure"] and not any(x.isdigit() for x in e["sure"])


def test_la_marca_mas_abajo_no_se_adelanta_en_ninguna_ciudad(ciudades):
    for c in ciudades:
        f = c["fall"]
        evac = REGLAS["modelo"].get(c["id"], {}).get("evac_m")
        if f["below_evac"] and f["below_evac"]["estimate"] and evac <= f["peak"]["level_m"] - 1:
            a, b = f["minus_1m"]["estimate"], f["below_evac"]["estimate"]
            assert (a["date"] or "9999") <= (b["date"] or "9999") and a["from"] <= b["from"] and (a["to"] or "9999") <= (b["to"] or "9999")


def test_la_frase_no_pasa_del_principio_del_rango(ciudades):
    for c in ciudades:
        f, k = c["fall"]["phrase"], c["fall"]["below_evac"]
        if f["kind"] == "sigue_sobre_la_marca" and k["estimate"]["date"]:
            assert f["until"] < k["estimate"]["from"]


def test_un_rio_muy_bajo_no_lleva_fecha():
    c = ce.Certeza("corrientes", "principal", 3.0, HOY, False)
    assert c.motivo == "bajo" and c.fecha_estimada("minus_1m", HOY, [0, 1], (1, 1, 1, 0)) is None


def test_mas_abajo_siempre_es_mas_tarde():
    c = ce.Certeza("corrientes", "principal", 8.2, HOY, True, True)
    camino = [8.2 - .02 * d for d in range(121)]
    a, b = c.chances(camino, 1, 7.2), c.chances(camino, 1, 7.0)
    assert all(x >= y for x, y in zip(a, b)) and a == sorted(a) and 0 <= a[0] and a[-1] <= 1


# ---------------------------------------------------------------- lo medido
def test_la_simulacion_le_gana_a_la_cuenta_anterior_y_a_la_frecuencia():
    """Entra solo si mejora. La única excepción medida: bajar un metro en Clorinda, un empate (2 %)."""
    for i, r in fechas.MEDIDA["rivers"].items():
        for k in ("minus_1m", "below_evac"):
            m = r["principal"]["tested"]["alto"][k]["all"]
            assert m["skill_frequency"] >= .25, (i, k)
            assert m["brier"] < m["brier_before"] or (i, k) == ("clorinda", "minus_1m") and m["skill_before"] >= -.02


def test_los_errores_guardados_pesan_igual_por_temporada():
    n = REGLAS["fecha_estimada"]["miembros_por_temporada"]
    for i, r in fechas.MEDIDA["rivers"].items():
        for x in r.values():
            assert all(1 <= len(v) <= n and all(len(e) == len(fechas.MEDIDA["days"]) for e in v) for g in x["members"].values() for v in g.values())
    e = fechas.errores("corrientes", "principal", "alto")
    t = fechas.MEDIDA["rivers"]["corrientes"]["principal"]["members"]["alto"]
    assert abs(sum(w for w, _ in e) - len(t)) < 1e-9 and all(len(v) == REGLAS["fecha_estimada"]["hasta_dia"] + 1 for _, v in e)


def test_el_acierto_que_se_dice_es_el_mas_bajo():
    m = fechas.MEDIDA["rivers"]["corrientes"]["principal"]["tested"]["alto"]["below_evac"]
    n, g, _ = fechas.acierto("corrientes", "principal", "alto", "below_evac", True, True)
    assert n == min(m[x]["in_range"] for x in ("all", "high_paraguay", "strong_nino")) // 10 and g == "strong_nino"
    assert fechas.acierto("corrientes", "principal", "alto", "below_evac", False, False)[1] == "all"


def test_el_estado_cumple_el_esquema():
    jsonschema = pytest.importorskip("jsonschema")
    jsonschema.validate(estado(), json.loads((RAIZ / "schema/estado_parana.schema.json").read_text("utf-8")))


def test_la_prueba_y_la_pagina_simulan_igual():
    np = pytest.importorskip("numpy")
    pytest.importorskip("pandas")
    import medir_certeza as M
    e = fechas.errores("itati", "principal", "alto")
    camino = np.array([8.9 - .03 * d for d in range(121)])
    ya = np.logical_or.accumulate(camino[None, 1:] + np.array([v[1:] for _, v in e]) <= 7.5 + .005, 1)
    w = np.array([w for w, _ in e])
    p = fechas.chances(list(camino), 1, 7.5, e)
    assert np.allclose((ya * w[:, None]).sum(0) / w.sum(), p[1:])
    ch, medio = np.array([p[1:]]), fechas.llega(p, .5)
    assert M.dia_en(ch, .5)[0] == medio
    import medir_fechas as F
    for curva in (12, 45):
        (d, a, z), _ = F.estimar(ch, np.array([curva]))
        x = fechas.estimar(p, curva if curva <= 30 else None)
        assert (d[0], a[0], z[0]) == (x[0], x[1], x[2] or 999)
