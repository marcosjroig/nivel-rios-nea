"""Afluentes, lluvia, El Niño y explicaciones."""
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import fuentes as fu  # noqa: E402
import lluvia as W  # noqa: E402
from cuenca import peso_lluvia  # noqa: E402
from estado import construir  # noqa: E402
from reglas import REGLAS  # noqa: E402

CAL = json.loads((RAIZ / "data/calibracion.json").read_text("utf-8"))
SUB = [s["id"] for r in json.loads((RAIZ / "data/subcuencas.json").read_text("utf-8"))["rios"].values() for s in r]
HOY = date(2026, 12, 28)


def estado(mm=None):
    ins = json.loads((RAIZ / "tests/insumos_prueba.json").read_text("utf-8"))
    ins["lluvia_afluentes"] = {"medida": {}, "medida_at": None, "prevista_at": None,
                               "prevista": {} if mm is None else {i: {(HOY + timedelta(days=k)).isoformat(): mm for k in range(1, 17)} for i in SUB}}
    return construir(ins, CAL, datetime.fromisoformat("2026-12-29T07:00:00-03:00"))


def altura(e, ciudad, dias):
    return next(c for c in e["cities"] if c["id"] == ciudad)["own"]["points"][dias - 1]["level_m"]


def test_el_pronostico_de_lluvia_cambia_la_curva():
    seco, mojado = estado(0.0), estado(25.0)
    for ciudad in ("corrientes", "clorinda", "formosa", "itati"):
        assert altura(mojado, ciudad, 30) > altura(seco, ciudad, 30) + 0.1, ciudad


def test_mas_lluvia_nunca_adelanta_la_fecha():
    for c in estado(5.0)["cities"]:
        if c["fall"]["stable"]:
            continue
        e = c["fall"]["minus_1m"]["scenarios"]
        assert e["poca"] <= e["normal"] <= (e["mucha"] or "9999")


def test_toda_tabla_y_grafica_explica_por_que():
    e = estado(5.0)
    textos = [e["basin"]["why_dams"], e["basin"]["why_nino"], *e["basin"]["why_compare"].values()]
    for c in e["cities"]:
        assert c["why"]["curve"][0]["title"] == "En resumen" and c["why"]["rain"] and c["why"]["tributaries"]
        textos += [x["text"] for x in c["why"]["curve"]] + [c["why"]["rain"], c["why"]["tributaries"], c["why"]["upstream"] or "x."]
    for t in textos:
        assert not re.search(r"None|nan|\{|percentil|residuo|datum|va a bajar", t), t


def test_sin_datos_de_afluentes_no_se_cae():
    ins = json.loads((RAIZ / "tests/insumos_prueba.json").read_text("utf-8"))
    ins.pop("lluvia_afluentes", None)
    ins["series"].pop("h_clorinda")
    assert construir(ins, CAL, datetime.fromisoformat("2026-12-29T07:00:00-03:00"))["cities"]


def test_lo_medido_manda_sobre_lo_previsto():
    p, f = W.serie_afluente({"2026-12-27": 5.0}, {"2026-12-27": 99.0, "2026-12-28": 7.0, "2026-12-29": 3.0, "2026-12-31": 1.0}, HOY, 3)
    assert p == [None, 5.0, 7.0] and f == [3.0]


def test_lluvia_contra_lo_normal():
    h = {"from": "1981-01-01", "rain": [2.0] * 16000}
    r = W.comparar_con_historia(h, date(2010, 1, 1), date(2010, 1, 10), 30.0)
    assert r["normal_mm"] == 20 and r["ratio"] == 1.5 and r["rank"] == 1


def test_reglas_md_es_la_configuracion():
    p, w = REGLAS["peso_lluvia"]["parana"], peso_lluvia("parana", 5)
    assert w(7) == 1 and w(200) == 1 - p["historia_maxima"]
    assert peso_lluvia("paraguay", 0.5) == 0 and peso_lluvia("paraguay", 3) == 1


def test_noticias_sin_repetidas_ni_enlaces_raros():
    js = {"articles": [{"title": "Crece el Paraná", "url": "https://a.ar/1", "seendate": "20261229T100000Z", "domain": "a.ar"},
                       {"title": "Crece el Paraná", "url": "https://b.ar/1", "seendate": "20261229T100000Z", "domain": "b.ar"},
                       {"title": "Malo", "url": "javascript:alert(1)", "seendate": "20261229T100000Z", "domain": "x"}]}
    assert fu.parse_noticias(js) == [{"title": "Crece el Paraná", "url": "https://a.ar/1", "site": "a.ar", "date": "2026-12-29"}]


def test_la_lluvia_prevista_cambia_los_primeros_7_dias():
    seco, mojado = estado(0.0), estado(25.0)
    for ciudad in ("corrientes", "clorinda", "itati", "asuncion"):
        assert altura(mojado, ciudad, 7) > altura(seco, ciudad, 7) + 0.03, ciudad


def test_un_dato_nunca_visto_no_dispara_la_cuenta():
    mod = {"features": ["a", "cst"], "horizons": {"7": {"coef": [-0.1, 0.0], "mean": [0, 0], "sd": [1, 1]}}}
    baja = lambda a, tope: W.trayectoria(8.0, {"a": a, "cst": 1.0}, mod, None, tope)[7]  # noqa: E731
    assert baja(9.0, 3) == baja(3.0, 3) == baja(3.0, None) and baja(9.0, None) < baja(9.0, 3)


def test_la_sombra_no_es_mas_angosta_que_el_error_medido():
    m80 = {int(k): v["margin"] / 100 for k, v in json.loads((RAIZ / "data/prueba_diaria.json").read_text("utf-8"))["rivers"]["corrientes"]["now"]["cm"].items()}
    c = next(c for c in estado(5.0)["cities"] if c["id"] == "corrientes")
    for k in (10, 14, 21, 30):
        p = c["own"]["points"][k - 1]
        assert p["high_m"] - p["level_m"] >= m80[k] - 0.02 and p["level_m"] - p["low_m"] >= m80[k] - 0.02


def _resumen(caudal, alturas, mm):
    """Resumen de Corrientes con ríos inventados: caudal(j) y alturas(j) para cada día j."""
    ins = json.loads((RAIZ / "tests/insumos_prueba.json").read_text("utf-8"))
    ins["outlook_ina"] = None
    for k, s in ins["series"].items():
        f = {"q_yacyreta_out": caudal, "q_itaipu_out": caudal, "h_corrientes": alturas, "h_clorinda": alturas, "h_formosa": alturas}.get(k)
        if f:
            n = len(s["points"])
            s["points"] = [[t, f(j - n + 1)] for j, (t, _) in enumerate(s["points"])]
    ins["lluvia_afluentes"] = {"medida": {}, "medida_at": None, "prevista_at": None, "prevista": {i: {(HOY + timedelta(days=k)).isoformat(): mm for k in range(1, 17)} for i in SUB}}
    e = construir(ins, CAL, datetime.fromisoformat("2026-12-29T07:00:00-03:00"))
    return next(c for c in e["cities"] if c["id"] == "corrientes")["why"]["curve"][0]["text"]


def test_el_resumen_se_adapta_a_cada_situacion():
    sube = _resumen(lambda j: 30000 + 500 * j, lambda j: 7.2 + .05 * j, 25.0)
    baja = _resumen(lambda j: 18000 - 400 * j, lambda j: 7.2 - .05 * j, 1.0)
    normal = _resumen(lambda j: 12000, lambda j: 3.5, 4.0)
    assert "puede crecer" in sube and "ya está bajando" not in sube
    assert "ya está bajando" in baja and "punto más alto" not in baja and "Debería frenar" not in baja
    assert "punto más alto" not in normal and "lejos de la marca de evacuación" in normal


def test_el_resumen_no_repite_el_motivo_y_da_rango():
    for c in estado(5.0)["cities"]:
        t = c["why"]["curve"][0]["text"]
        assert t.count("se vacía despacio") <= 1 and t.count("suele seguir lloviendo") <= 1
        if c["fall"].get("below_evac"):
            assert "marca de evacuación" in t
