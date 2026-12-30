"""Las causas de lluvia: el archivo tiene lo que la página necesita y sale de la cuenta que dice."""
import json
import math
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
R = json.loads((RAIZ / "data/razones_lluvia.json").read_text("utf-8"))
SUB = {s["id"]: s for r in json.loads((RAIZ / "data/subcuencas.json").read_text("utf-8"))["rios"].values() for s in r}
peor = lambda x: min(v[k] for v in (x["others"], x["this_flood"]) if v for k in ("pct", "pct_seasons"))  # noqa: E731


def test_las_tres_regiones_y_sus_ciudades():
    assert [r["id"] for r in R["regions"]] == ["lluvia_alto_parana", "lluvia_iguazu_misiones", "lluvia_paraguay_arriba"]
    for r in R["regions"]:
        assert r["days"] == 7 and all(set(r["cities"]) <= set(SUB[z]["reaches"]) for z in r["zones"])


@pytest.mark.parametrize("r", R["regions"], ids=lambda r: r["id"])
def test_las_franjas_cubren_todo_y_el_maximo_no_es_menos_que_lo_previsto(r):
    b = r["bands"]
    assert b[0]["from_mm"] == 0 and all(x["to_mm"] == y["from_mm"] for x, y in zip(b, b[1:]))
    for x in b:
        for y in (x, x["aim_80"]):
            assert y["times"] >= 1 and y["plus_mm"] >= 0 and y["cuts_tried"] >= 1
            assert y["others"]["days"] >= 20 and y["others"]["seasons"] >= 3
        assert x["times"] * x["to_mm"] + x["plus_mm"] >= x["aim_80"]["times"] * x["to_mm"] + x["aim_80"]["plus_mm"]


@pytest.mark.parametrize("r", R["regions"], ids=lambda r: r["id"])
def test_se_guarda_el_numero_mas_bajo(r):
    for x in (*r["bands"], *(b["aim_80"] for b in r["bands"]), r["more"], r["less"], *r["all"].values()):
        assert peor(x) == min(v[k] for v in x["detail"].values() for k in ("pct", "pct_seasons"))
        assert x["this_flood"] is None or x["this_flood"]["days"] >= 5


def test_la_chance_se_cumple_en_general():
    """Con todos los días, lo que buscaba 90 % no baja de 80 y lo que buscaba 80 no baja de 75, ni en octubre a marzo ni en esta crecida."""
    for r in R["regions"]:
        assert peor(r["all"]["90"]) >= 80 and peor(r["all"]["80"]) >= 75


def test_mirar_el_pronostico_dice_mas_que_no_mirarlo():
    for r in R["regions"]:
        for x in (r["more"], r["less"]):
            assert x["others"]["pct"] > x["without"]["others"]["pct"]


def test_la_cuenta_no_mira_la_temporada_que_prueba():
    np, pd = pytest.importorskip("numpy"), pytest.importorskip("pandas")
    import medir_razones_lluvia as m
    F = m.region(m.REGIONES[1][2]).dropna(subset=["p"])
    antes = m.afuera(F, "p", .9)
    G, q = F.copy(), np.asarray(F.t == F.t.max())
    G.loc[q, "nasa"] = 900.0  # si esa temporada hubiera sido un diluvio, su propio X no cambia
    assert (m.afuera(G, "p", .9)[q] == antes[q]).all() and (m.afuera(G, "p", .9)[~q] != antes[~q]).any()
    assert pd.notna(antes).all()


def test_las_semanas_estan_bien_alineadas():
    """7 días desde el siguiente al del pronóstico, contra la lluvia guardada."""
    pytest.importorskip("pandas")
    from datetime import date

    import medir_razones_lluvia as m
    h = json.loads((RAIZ / "data/lluvia_historica.json").read_text("utf-8"))
    F = m.region(["misiones"])
    d = F.index[500]
    i = (d.date() - date.fromisoformat(h["from"])).days
    assert math.isclose(F.nasa.iloc[500], sum(h["rain"]["misiones"][i + 1:i + 8]), abs_tol=1e-6)


def test_el_archivo_sale_de_los_datos_guardados(tmp_path, monkeypatch):
    pytest.importorskip("pandas")
    import medir_razones_lluvia as m
    monkeypatch.setattr(m, "ARCHIVO", tmp_path / "r.json")
    monkeypatch.setattr(sys, "argv", ["x"])
    m.main()
    nuevo = json.loads((tmp_path / "r.json").read_text("utf-8"))
    for a, b in zip(nuevo["regions"], R["regions"]):  # la NASA corrige sus últimos meses: puede moverse un poco sin que nada esté mal
        for x, y in zip(a["bands"], b["bands"]):
            assert abs(x["times"] - y["times"]) <= .1 and abs(x["plus_mm"] - y["plus_mm"]) <= 3
