"""Calidad de los datos: deducir la última altura que falta, fechas de los veranos con horario cambiado y archivos medidos."""
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import completar  # noqa: E402
import fuentes as fu  # noqa: E402
import motor as m  # noqa: E402
from estado import construir  # noqa: E402

leer = lambda p: json.loads((RAIZ / p).read_text("utf-8"))  # noqa: E731
CONF, CAL = leer("data/completar.json"), leer("data/calibracion.json")
HOY = date(2026, 12, 28)
SUMA = {"a": [{"with": ["b"], "days": {"1": {"coef": [1, 0, 0], "intercept": 0, "margin_cm": 5}, "2": {"coef": [.5, 0, 0], "intercept": .1, "margin_cm": 9}}}]}


def serie(*v, hasta=HOY):
    return {hasta - timedelta(days=len(v) - 1 - i): x for i, x in enumerate(v)}


def test_deduce_con_lo_que_cambio_el_vecino_y_dice_su_margen():
    A = {"a": serie(5, 5, 5, 5, None), "b": serie(3, 3, 3, 3, 3.2)}
    assert completar.deducir(A, "a", HOY, SUMA) == {"value": 5.2, "margin_cm": 5, "days": 1, "with": ["b"]}
    A = {"a": serie(5, 5, 5, 5, None, None), "b": serie(3, 3, 3, 3, 3.1, 3.4)}
    assert completar.deducir(A, "a", HOY, SUMA)["value"] == 5.3


@pytest.mark.parametrize("a,b", [((5, 5, 5, 5, 5), (3, 3, 3, 3, 3)), ((5, 5, 5, 5, None), (3, 3, 3, 3, None)), ((5, 5, 5, 5, None, None, None), (3,) * 7), ((5, None), (3, 3))],
                         ids=["hay lectura", "falta el vecino", "pasó el límite de días", "no hay historia"])
def test_no_deduce_si_no_corresponde(a, b):
    assert completar.deducir({"a": serie(*a), "b": serie(*b)}, "a", HOY, SUMA) is None


def test_nunca_se_completa_con_mas_margen_que_el_limite_ni_puertos_que_no_se_pueden():
    assert "iguazu" not in CONF["ports"] and "posadas" not in CONF["ports"]
    for ops in CONF["ports"].values():
        for o in ops:
            assert list(o["days"]) == [str(k) for k in range(1, len(o["days"]) + 1)] and len(o["days"]) <= 7
            for c in o["days"].values():
                assert c["margin_cm"] <= CONF["max_margin_cm"] and c["error_cm"] < c["repeat_cm"] and c["seasons"] >= 5 and len(c["coef"]) == len(o["with"]) + 2


def estado(falta=(), dias=0):
    ins = leer("tests/insumos_prueba.json")
    for p in falta:
        s = ins["series"]["h_" + p]
        s["points"] = [x for x in s["points"] if m.parse_t(x[0]).astimezone(m.ART).date() <= HOY - timedelta(days=dias)]
    return construir(ins, CAL, datetime.fromisoformat("2026-12-29T07:00:00-03:00"))


def curva(e, ciudad):
    return next(c for c in e["cities"] if c["id"] == ciudad)["own"]


def test_si_un_vecino_no_publico_la_curva_casi_no_cambia_y_se_avisa():
    con, sin = curva(estado(), "formosa"), curva(estado(["clorinda"], 1), "formosa")
    assert "deducida" not in (con["notice"] or "")
    assert "Falta la última lectura de Clorinda" in sin["notice"] and "no medida" in sin["notice"]
    assert abs(con["points"][6]["level_m"] - sin["points"][6]["level_m"]) < .1


def test_la_lectura_de_la_propia_ciudad_nunca_se_deduce():
    c = next(x for x in estado(["corrientes"], 1)["cities"] if x["id"] == "corrientes")
    assert "lectura de Corrientes: usamos" not in json.dumps(c, ensure_ascii=False)


def test_las_lecturas_de_0_h_quedan_en_su_dia_tambien_en_los_veranos_con_otro_horario():
    assert fu._iso("2008-01-10T02:00:00.000Z")[:10] == "2008-01-10"
    assert fu._iso("1990-01-10T02:00:00.000Z")[:10] == "1990-01-10"
    assert fu._iso("2026-12-29T03:00:00.000Z")[:10] == "2026-12-29" and fu._iso("2026-12-29T03:00:00.000Z").endswith("-03:00")


def test_las_correcciones_van_aparte_y_con_su_prueba():
    c = leer("data/correcciones_datos.json")
    a = leer("data/alturas_historicas.json")
    i0 = date.fromisoformat(a["from"])
    for x in c["dates"]:
        i, n = (date.fromisoformat(x["from"]) - i0).days, (date.fromisoformat(x["to"]) - date.fromisoformat(x["from"])).days + 1
        assert all(len(v) == n for v in x["values"].values())
        v, g = x["values"]["corrientes"], a["levels"]["corrientes"][i:i + n]
        assert sum(p is not None and q is not None and abs(p - q) < .005 for p, q in zip(v[2:-1], g[1:-2])) > .95 * (n - 3)  # lo guardado es lo mismo, un día antes
    assert all(x["evidence"] for x in c["scale"] + c["restored"])


def test_cada_fuente_tiene_error_medido_o_dice_que_no_se_pudo():
    F = leer("data/calidad_datos.json")["sources"]
    assert len({f["id"] for f in F}) == len(F) >= 15
    for f in F:
        assert f["name"] and f["last"] and 0 < f["coverage_pct"] <= 100 and f["error_text"]
        if f["error"] is None:
            assert "no se pudo medir" in f["error_text"]
        else:
            assert f["error"]["unit"] in ("cm", "%") and f["error"]["against"] and f["error"]["p80"] is not None and f["error"]["kind"] in ("segunda_lectura", "misma_lectura", "techo")
