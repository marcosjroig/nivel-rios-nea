"""Textos que un vecino lee juntos: no se contradicen, dicen el plazo y los límites salen de REGLAS.md."""
import re
import sys
from pathlib import Path

import pytest

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / "scripts")]
import porque  # noqa: E402
from reglas import REGLAS  # noqa: E402
from test_textos import CIUDADES, INS, RAIZ, REAL, ciudad, estado, facil  # noqa: E402

HTML, JS = ((RAIZ / "web" / f).read_text("utf-8") for f in ("index.html", "app.js"))


def nodo(e, i):
    return next(n for n in e["nodes"] if n["id"] == i)


def test_posadas_dice_lo_que_se_movio_en_el_mes():
    c = ciudad(REAL, "posadas")
    v = [p["level_m"] for p in c["observed"]]
    movio = f"se movió {round((max(v) - min(v)) * 100)} cm"
    for t in (facil(REAL, "posadas"), c["why"]["curve"][0]["text"]):
        assert movio in t and "por encima de su altura habitual (9,84 m)" in t
        assert not re.search("de siempre|dentro de lo habitual|unos 20 cm|cambia poco", t), t
    assert "de siempre" not in JS and "unos 20 cm" not in JS and "cambia poco" not in c["intro"]
    e = estado(rios={"h_posadas": lambda j: 9.84})
    assert "está en su altura habitual" in facil(e, "posadas") and "se movió 0 cm" in facil(e, "posadas")


def test_los_limites_de_lluvia_salen_de_reglas(monkeypatch):
    assert REAL["basin"]["rain_compared"] == REGLAS["lluvia_comparada"]
    assert not re.search(r"[<>]= ?(1\.15|0\.85)", JS)
    assert not re.search(r"1\.15|1\.3\b", (RAIZ / "scripts/porque.py").read_text("utf-8"))
    t = lambda: " ".join(x["text"] for x in ciudad(estado(), "clorinda")["why"]["curve"])  # noqa: E731
    assert "En el Pantanal, más arriba" in t()
    monkeypatch.setitem(REGLAS["lluvia_comparada"], "mucha", 9)
    assert "En el Pantanal, más arriba" not in t()


@pytest.mark.parametrize("i", CIUDADES)
def test_donde_mas_llovio_no_contradice_la_tabla(i):
    c = ciudad(REAL, i)
    filas = [r for r in REAL["rain_matrix"] if i in r["lag_by_city"]]
    lejos, local = [r for r in filas if not r["local"]], next(r for r in filas if r["local"])
    t = c["why"]["rain"]
    assert not t.startswith("Donde más llovió")
    assert (f"De las cuencas que le mandan agua a {c['name']}" in t) == (len(lejos) > 1)
    assert f"En la ciudad cayeron {round(local['last5_mm'])} mm en 5 días" in t


def test_el_iguazu_dice_donde_se_mide_y_su_flecha_es_la_del_caudal(monkeypatch):
    monkeypatch.setitem(INS["series"], "q_af_iguazu", {**INS["series"]["q_andresito"], "source": "ons"})
    con = estado()
    x = next(t for t in con["basin"]["tributaries"] if t["id"] == "iguazu")
    assert x["flow_place"] == "Salto Caxias" and "en Andresito" in JS and "x.flow_place" in JS
    assert all(bool(t["flow_place"]) == (t["flow_m3s"] is not None) for t in REAL["basin"]["tributaries"])
    e = estado(rios={"q_andresito": lambda j: 2000 + 100 * j, "h_iguazu": lambda j: 20 - j})
    assert nodo(e, "iguazu")["main"]["flow_trend"] == "sube" and nodo(e, "iguazu")["trend"] == "baja"


def test_las_represas_dicen_el_plazo():
    # igual que hace una semana, pero con una suba en el medio
    e = estado(rios={"q_itaipu_out": lambda j: 28000 + (3800 if -6 <= j <= -3 else 0)})
    t = ciudad(e, "corrientes")["why"]["curve"][1]["text"]
    assert "casi lo mismo que hace 7 días: 28.000 m³/s, aunque en los últimos 3 días bajó 3.800 m³/s" in t
    crece = ciudad(estado(rios={"q_yacyreta_out": lambda j: 36000 + 400 * j, "h_clorinda": lambda j: 9.5 + .1 * j}), "corrientes")["why"]["curve"][0]["text"]
    assert "Yacyretá suelta más agua que hace 7 días" in crece and "el Paraguay sigue creciendo (70 cm en 7 días)" in crece
    for di in (-400, 400):
        assert "agua que el día anterior" in facil(estado(rios={"q_itaipu_out": lambda j: 28000 + di * j}), "iguazu")
    assert 'sube: "sube", baja: "baja"' not in JS and "Subió en un día" in HTML


@pytest.mark.parametrize("i", CIUDADES)
def test_primero_la_lluvia_de_ahora_y_despues_la_de_otras_veces(i):
    t = ciudad(REAL, i)["why"]["tributaries"]
    if i != "posadas":
        assert t.index("La lluvia que viene ahora") < t.index("En otras crecidas, no en esta")


def test_si_el_nino_da_al_reves_se_dice():
    w = REAL["basin"]["why_days"]
    assert w["corrientes"] is None and "pasó al revés: 34 días contra 48" in w["clorinda"] and "No sabemos por qué" in w["clorinda"]
    assert porque.dias_nino({"days_1m": {"clorinda_con": {"median": 50}, "clorinda_sin": {"median": 48}}}, "clorinda") is None


def test_son_180_dias_y_no_181():
    for x in REAL["basin"]["compare"].values():
        assert max(f["days_over"] for f in x["strong"]) == 180
        assert next(f for f in x["strong"] if f["year"] == 2023)["days_over"] == 0


def test_palabras_del_vecino():
    viejas = ["Prob. hoy", "Impacto est.", "<th>Tendencia", "Mapa de ruta fluida", "Desborde de ribera", "Ruta de flujo", "Sombra: margen", 'evacuacion: "Sobre evacuación"', ">Sobre evacuación"]
    assert not [x for x in viejas if x in HTML + JS]
    assert not [r["impact_note"] for r in REAL["rain_matrix"] if re.search("no lineal|incertidumbre", r["impact_note"] or "")]
    assert HTML.count("propio cero") == 1 and JS.count("propio cero") == 1
    assert "Rombo: lo que calcula el INA" in JS and "Zona gris: el río puede andar por ahí" in JS and "Son dos cálculos distintos" in JS


@pytest.mark.parametrize("i", CIUDADES)
def test_la_advertencia_se_dice_una_vez(i):
    assert facil(REAL, i).count("más de cuatro meses") <= 1
