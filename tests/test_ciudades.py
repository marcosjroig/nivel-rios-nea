import json
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
from estado import construir  # noqa: E402

CAL = json.loads((RAIZ / "data/calibracion.json").read_text("utf-8"))


def estado():
    ins = json.loads((RAIZ / "tests/insumos_prueba.json").read_text("utf-8"))
    return construir(ins, CAL, datetime.fromisoformat("2026-12-29T07:00:00-03:00"))


def test_cada_ciudad_tiene_su_escala_y_su_nodo():
    e = estado()
    nodos = {n["id"]: n for n in e["nodes"]}
    for c in e["cities"]:
        assert c["observed"][-1]["level_m"] == nodos[c["id"]]["main"]["level_m"]
        assert all(u["node"] in nodos for u in c["upstream"])


def test_formosa_no_recibe_agua_de_las_represas():
    c = {x["id"]: x for x in estado()["cities"]}
    for ciudad in ("formosa", "clorinda", "asuncion"):
        assert not {"itaipu", "yacyreta", "iguazu"} & {u["node"] for u in c[ciudad]["upstream"]}


def test_toda_ciudad_dice_cuando_baja():
    for c in estado()["cities"]:
        f, pts = c["fall"], c["own"]["points"]
        assert pts and f
        if f["stable"]:
            continue
        assert max(p["level_m"] for p in pts) > pts[-1]["level_m"], "la curva tiene que terminar bajando"
        for k in (f["below_evac"], f["minus_1m"]):
            if k and k["when"] == "rango":
                assert f["peak"]["from"] <= k["early"] <= k["mid"] <= k["late"] <= pts[-1]["date"]
        assert "Cuándo baja" in [x["title"] for x in next(n for n in estado()["nodes"] if n["id"] == c["id"])["easy"]]


def test_cada_ciudad_tiene_lluvia_local():
    e = estado()
    for c in e["cities"]:
        assert any(r["local"] and c["id"] in r["lag_by_city"] for r in e["rain_matrix"])


def test_facil_explica_y_no_usa_jerga():
    for n in estado()["nodes"]:
        texto = " ".join(x["text"] for x in n["easy"])
        assert len(n["easy"]) >= 2 and len(texto) > 200, n["id"]
        for jerga in ("datum", "balance", "residuo", "aforo", "percentil", "None", "nan"):
            assert jerga not in texto, (n["id"], jerga)


def test_facil_dice_que_hacer_segun_el_riesgo():
    e = {n["id"]: n for n in estado()["nodes"]}
    assert "bolso" in e["itati"]["easy"][-1]["text"] and "urgente" in e["posadas"]["easy"][-1]["text"]


def test_metros_en_palabras():
    from textos import en_palabras
    assert [en_palabras(x) for x in (1.48, 1.27, 2.10, 1.84, 0.12, 1.0)] == [
        "un metro y medio", "más de un metro", "más de dos metros", "casi dos metros", "12 cm", "un metro"]
