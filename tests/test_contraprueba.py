"""La contraprueba, con una crecida del Paraná guardada (no los datos del día) y con datos rotos a propósito."""
import copy
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import contraprueba as cp  # noqa: E402

CONF = json.loads(cp.ARCHIVO.read_text("utf-8"))
HOY = date(2026, 12, 28)


@pytest.fixture()
def S():
    return copy.deepcopy(json.loads((RAIZ / "tests" / "insumos_cuenta.json").read_text("utf-8"))["series"])


def poner(S, serie, dia, v):
    pts = S[serie]["points"]
    S[serie]["points"] = [p for p in pts if p[0][:10] != dia.isoformat()] + ([[dia.isoformat(), v]] if v is not None else [])


def real(S, serie, dia):
    return next(v for t, v in S[serie]["points"] if t[:10] == dia.isoformat())


def test_el_reparto_suma_y_cierra(S):
    b = cp.bloque(S)
    assert b["date"] == HOY.isoformat() and b["closes"] and b["doubtful"] == []
    assert abs(b["paraguay"]["m3s"] + b["parana"]["m3s"] - b["total"]["m3s"]) <= 100
    assert abs(sum(p["m3s"] for p in b["parts"]) - b["total"]["m3s"]) <= 200
    assert b["paraguay"]["pct"] + b["parana"]["pct"] == 100
    assert all(p["margin_m3s"] > 0 for p in b["parts"])
    assert 40000 < b["total"]["m3s"] < 50000  # la curva publicada daba 38.075 y los dos ríos, 47.700


@pytest.mark.parametrize("roto,motivo", [(None, "falta"), (3420 / 2, "absurdo"), (21000.0, "no_cierra"), (99999.0, "absurdo")])
def test_yacireta_mal_o_ausente_se_deduce(S, roto, motivo):
    """El ejemplo del dueño: Itaipú manda mucho, Corrientes está alto y Yacyretá dice otra cosa."""
    dia = HOY - timedelta(days=1)
    v = real(S, "q_yacyreta_out", dia)
    poner(S, "q_yacyreta_out", dia, roto)
    d = [x for x in cp.bloque(S)["doubtful"] if x["id"] == "yacyreta" and x["date"] == dia.isoformat()]
    assert len(d) == 1 and d[0]["reason"] == motivo
    assert abs(d[0]["deduced_m3s"] - v) <= 1.5 * d[0]["margin_m3s"]
    assert "deducido, no medido" in d[0]["text"]


def test_yacireta_congelada_se_ve(S):
    """Repite el número de cuando el río venía bajo."""
    for k in range(4):
        poner(S, "q_yacyreta_out", HOY - timedelta(days=k), 26000.0)
    d = [x for x in cp.bloque(S)["doubtful"] if x["id"] == "yacyreta"]
    assert d and {x["reason"] for x in d} <= {"repetido", "no_cierra"}


def test_itaipu_mala_no_ensucia_a_yacireta(S):
    dia = HOY - timedelta(days=1)
    v = real(S, "q_itaipu_out", dia)
    poner(S, "q_itaipu_out", dia, v / 2)
    d = cp.bloque(S)["doubtful"]
    assert [x["id"] for x in d] == ["itaipu"]
    assert abs(d[0]["deduced_m3s"] - v) <= 2 * d[0]["margin_m3s"]


def test_sin_ningun_dato_de_yacireta_igual_reparte(S):
    antes = cp.bloque(S)
    S["q_yacyreta_out"]["points"] = []
    b = cp.bloque(S)
    assert abs(b["parana"]["m3s"] - antes["parana"]["m3s"]) <= b["parana"]["margin_m3s"]
    assert [x["reason"] for x in b["doubtful"]] == ["falta"] * CONF["report_days"]


def test_si_faltan_series_no_rompe(S):
    assert cp.bloque({}) is None
    solo = {k: S[k] for k in ("h_corrientes", "h_formosa")}
    b = cp.bloque(solo)
    assert [p["id"] for p in b["parts"]] == ["paraguay"] and b["parana"]["m3s"] > 0
    assert cp.bloque({"h_corrientes": S["h_corrientes"]}) is None
    assert cp.seguro({"h_corrientes": {"points": [["mal", 1]]}}) is None


def test_un_rio_quieto_no_reparte_el_cambio(S):
    s = cp.lecturas(S)
    o = cp.reparto(s, HOY, CONF)
    c, t = cp.cambio(o, o, 7, HOY, CONF)
    assert not c["clear"] and "cambió poco" in t


def test_subir_lleva_mas_agua_que_bajar():
    assert cp.caudal_corrientes(7, .3, CONF) > cp.caudal_corrientes(7, 0, CONF) > cp.caudal_corrientes(7, -.3, CONF)
    ta = CONF["corrientes"]["table"]
    assert all(b[1] > a[1] and b[0] > a[0] for a, b in zip(ta, ta[1:]))


def test_los_pesos_del_viaje_suman_uno():
    for q in ("yacyreta", "itaipu", "iguazu"):
        for r in ("low", "high"):
            assert abs(sum(CONF["travel"][q][r].values()) - 1) < .01


def test_entra_en_el_estado(S):
    from datetime import datetime
    import jsonschema
    from estado import construir
    from motor import ART
    leer = lambda p: json.loads((RAIZ / p).read_text("utf-8"))  # noqa: E731
    e = construir(leer("tests/insumos_cuenta.json"), leer("data/calibracion.json"), datetime(2026, 12, 29, 14, tzinfo=ART))
    jsonschema.validate(e, leer("schema/estado_parana.schema.json"))
    assert e["basin"]["balance"]["date"] == HOY.isoformat()


def _estado(h_corrientes):
    from datetime import datetime
    from estado import construir
    from motor import ART
    leer = lambda p: json.loads((RAIZ / p).read_text("utf-8"))  # noqa: E731
    ins = leer("tests/insumos_cuenta.json")
    sube = h_corrientes - ins["series"]["h_corrientes"]["points"][-1][1]
    for p in ins["series"]["h_corrientes"]["points"]:
        p[1] = round(p[1] + sube, 2)
    return construir(ins, leer("data/calibracion.json"), datetime(2026, 12, 29, 14, tzinfo=ART))


@pytest.mark.parametrize("altura,nivel", [(8.27, "high"), (4.0, "low")])
def test_todos_dicen_los_mismos_dias_de_viaje(altura, nivel):
    """Tabla, textos y contraprueba leen de un solo lugar, según el río esté alto o bajo."""
    e = _estado(altura)
    d = CONF["travel"]["days"]["corrientes"]
    ciudad = next(c for c in e["cities"] if c["id"] == "corrientes")
    tabla = {u["node"]: [x // 24 for x in u["lag_h"]] for u in ciudad["upstream"]}
    partes = {p["id"]: p["days"] for p in e["basin"]["balance"]["parts"]}
    for q in ("itaipu", "iguazu"):
        assert tabla[q] == partes[q] == d[q][nivel]
    assert tabla["yacyreta"] == partes["resto_parana"] == d["yacyreta"][nivel]
    nodo = {n["id"]: " ".join(x["text"] for x in n["easy"]) for n in e["nodes"]}
    assert "A Corrientes en {} a {} días".format(*d["itaipu"][nivel]) in nodo["itaipu"]
    assert "A Corrientes en {} a {}.".format(*d["yacyreta"][nivel]) in nodo["yacyreta"]


def test_el_corte_del_rio_alto():
    x = CONF["travel"]["high_from_m"]
    assert cp.llegada("itaipu", "corrientes", x, CONF) == [4, 8] and cp.llegada("yacyreta", "corrientes", x, CONF) == [3, 7]
    assert cp.llegada("itaipu", "corrientes", x - .01, CONF) == CONF["travel"]["days"]["corrientes"]["itaipu"]["low"]
    assert cp.llegada("itaipu", "formosa", x, CONF) is None
    for q in ("yacyreta", "itaipu", "iguazu"):  # los días que se dicen son los que usa el reparto
        for r in ("low", "high"):
            k = [int(j) for j in CONF["travel"][q][r]]
            assert CONF["travel"]["days"]["corrientes"][q][r] == [min(k), max(k)]


def test_la_lluvia_del_iguazu_no_llega_antes_que_su_agua():
    for c in ("corrientes", "paso_patria", "itati"):
        for h in (4, 8):
            ll, agua = cp.llegada_lluvia("iguazu", c, h, CONF), cp.llegada("iguazu", c, h, CONF)
            assert ll[0] >= agua[0] and ll[1] >= agua[1]
    e = _estado(8.27)
    fila = next(r for r in e["rain_matrix"] if r["id"] == "iguazu")
    assert fila["lag_by_city"]["corrientes"] == [24 * x for x in CONF["travel"]["rain"]["iguazu"]["corrientes"]["high"]]


def test_record_en_cualquier_puerto_con_maximo_conocido():
    nodos = {n["id"]: n for n in _estado(9.10)["nodes"]}
    assert nodos["corrientes"]["status"] == "record"
    assert next(n for n in _estado(8.27)["nodes"] if n["id"] == "corrientes")["status"] == "evacuacion"
