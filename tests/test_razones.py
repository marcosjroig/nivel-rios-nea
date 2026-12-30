"""Cómo llegamos a esta conclusión: las causas de ríos, medidas y aplicadas sin numpy."""
import copy
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import razones_rios as z  # noqa: E402

D = json.loads(z.ARCHIVO.read_text("utf-8"))
HOY = date(2026, 12, 29)


def series(yac=lambda k: 30000):
    """k: días hacia atrás."""
    de = lambda f: {"points": [[(HOY - timedelta(days=k)).isoformat(), f(k)] for k in range(20, -1, -1)]}  # noqa: E731
    fijo = {"itaipu": 20000, "itaipu_in": 20000, "iguazu": 1000, "porto_primavera": 9000, "paranapanema": 2000, "ivai": 1500, "piquiri": 1000, "ivinhema": 1500, "amambai": 200, "iguatemi": 200}
    s = {z.SERIES[k]: de(lambda _, v=v: v) for k, v in fijo.items()}
    return s | {"q_yacyreta_out": de(yac), "h_clorinda": de(lambda k: 9.6 - .1 * k), "h_asuncion": de(lambda k: 9.3), "h_formosa": de(lambda k: 10.5 - .1 * k), "h_concepcion": de(lambda k: 9.4 + .1 * min(k, 3))}


def todas():
    for k, c in D["causes"].items():
        for x in (c["cities"].values() if "cities" in c else [c]):
            yield k, x
    for c in D["total"]["rivers"].values():
        yield "total", c["both"]


def test_lo_medido_tiene_casos_y_temporadas():
    for k, x in todas():
        o = x["others"]
        assert o["seasons"] >= 7 and o["days"] >= o["cases"] >= o["seasons"] * .8 and 0 <= o["pct"] <= 100, k
    for n in ("yacyreta", "itaipu", "iguazu"):
        c = D["causes"][n]
        assert c["cuts_tried"] == len(c["cuts"]) and c["without_condition"]["others"]["days"] >= c["others"]["days"]
        assert abs(sum(c["arrives"].values()) - 1) < .01 and max(map(int, c["arrives"])) <= c["days_ahead"]  # llega a tiempo a la fecha de la conclusión
        assert c["error_m3s"]["ours"] < c["error_m3s"]["same_as_today"]


def test_el_total_es_el_del_acuerdo_y_no_un_promedio():
    a = json.loads((RAIZ / "data" / "acuerdo.json").read_text("utf-8"))["rivers"]
    for c, x in D["total"]["rivers"].items():
        for mio, suyo in (("others", "both"), ("this_flood", "this_flood")):
            assert abs(x["both"][mio]["pct"] - a[c][suyo]["pct"]) <= 3


def test_yacyreta_cumple_o_no_segun_lo_que_viene():
    baja = z.causas(series(lambda k: 27000 + 800 * k), HOY)["yacyreta"]
    s = series(lambda k: 36000 - 600 * k)
    for k in ("q_itaipu_out", "q_itaipu_in"):
        s[k] = {"points": [[d, 33000 + 600 * i] for i, (d, _) in enumerate(s[k]["points"])]}  # y arriba viene más
    sube = z.causas(s, HOY)["yacyreta"]
    assert baja["state"] == "baja" and baja["pct"] == z.el_mas_bajo(D["causes"]["yacyreta"])
    assert sube["state"] == "no_se_sabe" and sube["pct"] < 80


def test_el_iguazu_sin_crecida_no_se_afirma():
    x = z.causas(series(), HOY)["iguazu"]
    assert x["state"] == "no_se_sabe" and x["pct"] < 80


def test_el_paraguay_sube_menos_solo_si_baja_concepcion():
    s = series()
    r = z.causas(s, HOY)
    assert r["paraguay_clorinda"]["state"] == "sube_menos" and r["paraguay_asuncion"]["state"] == "no_se_sabe"
    s = copy.deepcopy(s)
    s["h_concepcion"]["points"][-1][1] = 10
    assert z.causas(s, HOY)["paraguay_clorinda"]["state"] == "no_se_sabe"


@pytest.mark.parametrize("falta,sin", [("q_yacyreta_out", "yacyreta"), ("q_ivai", "itaipu"), ("h_concepcion", "paraguay_formosa")])
def test_si_falta_un_dato_esa_causa_no_aparece(falta, sin):
    s = series()
    s.pop(falta)
    assert sin not in z.causas(s, HOY)


def test_se_muestra_el_mas_bajo():
    f = lambda e, d=9: z.el_mas_bajo({"others": {"pct": 90, "pct_seasons": 85}, "this_flood": e and {"pct": e, "days": d}})  # noqa: E731
    assert f(70) == 70 and f(70, 4) == 85 and f(None) == 85


def test_bermejo_y_pilcomayo_son_los_rios_y_no_el_paraguay():
    b = json.loads((RAIZ / "data" / "bermejo_pilcomayo.json").read_text("utf-8"))
    for k in ("bermejo", "pilcomayo"):
        assert b[k]["typical_m3s"] < 500  # el Paraguay lleva 3.000
        q = [x[2] for x in b[k]["level_m_to_m3s"]]
        assert q[-1] > q[0]
