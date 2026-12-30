"""Cómo llegamos a esta conclusión. Los números de este archivo son DE PRUEBA: inventados, y nunca salen de acá."""
import copy
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(RAIZ / "tests"), str(RAIZ / "scripts")]
import fetch_and_balance as fb  # noqa: E402
import razones as rz  # noqa: E402
from test_evidencia import hacer, servicios  # noqa: E402

JS, CSS, HTML = ((RAIZ / "web" / f).read_text("utf-8") for f in ("app.js", "estilo.css", "index.html"))
HOY = date(2026, 12, 28)
MARCA = "DATO DE PRUEBA"


def med(pct, pct_t=None, esta=None, dias=20, temporadas=12):
    return {"others": {"days": 100, "seasons": temporadas, "pct": pct, "pct_seasons": pct_t or pct}, "this_flood": None if esta is None else {"days": dias, "pct": esta}}


PRUEBA = {
    "razones.json": {"note": MARCA, "causes": {
        "iguazu": {"days_ahead": 7, "when": {"jump_pct": 30, "from_m3s": 2000}, **med(81, 82, 69)},
        "yacyreta": {"days_ahead": 7, "when": {"from_m3s": 25000, "drop_pct": 3}, **med(82, 90, 100, temporadas=5)},
        "paraguay": {"days_ahead": 7, "when": {"rise_cm": 20, "drop_cm": 10}, "cities": {"clorinda": med(93, 95, 100, 4), "asuncion": med(94), "formosa": med(88, 91)}}}},
    "razones_lluvia.json": {"note": MARCA, "regions": [
        {"id": "lluvia_alto_parana", "name": "el Alto Paraná", "zones": ["paranaiba", "grande", "tiete", "paranapanema", "ivai_piquiri"], "cities": ["corrientes", "paso_patria", "itati"], "days": 7,
         "bands": [{"from_mm": 0, "to_mm": 20, "max_mm": 41, **med(85)}, {"from_mm": 20, "to_mm": 60, "times": 1.5, "plus_mm": 10, **med(84)}]},
        {"id": "lluvia_paraguay", "name": "el norte de Paraguay", "zones": ["norte_paraguay", "chaco"], "cities": ["asuncion", "clorinda", "formosa"], "days": 7, "bands": [{"from_mm": 0, "to_mm": 60, "max_mm": 60, **med(85)}]}]},
    "calidad_datos.json": {"note": MARCA, "data": [{"name": "Altura del río", "error_text": "texto de prueba"}, {"name": "Solo Formosa", "error_text": "texto de prueba", "cities": ["formosa"]}]},
}


@pytest.fixture
def archivos(monkeypatch, tmp_path):
    def poner(x):
        for f in tmp_path.iterdir():
            f.unlink()
        for k, v in x.items():
            (tmp_path / k).write_text(json.dumps(v), "utf-8")
    monkeypatch.setattr(rz, "CARPETA", tmp_path)
    poner(PRUEBA)
    return poner


def salto(ins, de=1500, a=2900):
    """El Iguazú salta el último día."""
    p = ins["series"]["q_andresito"]["points"]
    p[-2][1], p[-1][1] = de, a


def de(e, i):
    return next(c for c in e["cities"] if c["id"] == i)["fall"]["evidence"]["reasons"]


def con(cambiar=lambda i: None):
    return hacer(lambda i: (servicios(i, 2), cambiar(i)))


ids = lambda r: [c["id"] for c in r["causes"]]  # noqa: E731


def test_todo_junto_cumple_el_esquema_y_el_total_se_mide_solo(archivos):
    e = con(salto)
    fb.validar(json.loads(json.dumps(e)))
    r = de(e, "corrientes")
    assert {"iguazu", "yacyreta", "paraguay", "lluvia_alto_parana"} <= set(ids(r))
    x = json.loads(rz.acuerdo.ARCHIVO.read_text("utf-8"))["rivers"]["corrientes"]
    assert r["total_pct"] == min(x["both"]["pct"], x["both"]["pct_seasons"], x["this_flood"]["pct"])
    assert f"sin mirar nada más: {x['any']['pct']}" in r["total_text"] and f"el recuadro dice {r['total_pct'] // 10} de 10" in r["total_text"]
    assert "No es el promedio de las causas" in r["total_text"]
    assert re.fullmatch(r"El \d+/\d+ el río estaría más bajo que hoy\.", r["claim"])
    assert [d["name"] for d in r["data"]] == ["Altura del río"]
    assert not re.search(r"\d\.\d{1,2}(\D|$)", json.dumps(r, ensure_ascii=False)), "miles con decimales"
    assert "Pilcomayo" in r["unknown"] and len(r["if"]) == 3
    assert not re.search(r"\bva a\b|percentil|residuo", json.dumps(r, ensure_ascii=False))


def test_sin_archivos_queda_solo_lo_que_ya_estaba_medido(archivos):
    archivos({})
    e = con(salto)
    fb.validar(json.loads(json.dumps(e)))
    r = de(e, "corrientes")
    assert r is None or ({c["id"] for c in r["causes"] if c["dir"] == "baja"} == {"itaipu"} and r["data"] == [])
    assert de(e, "formosa") is None
    archivos({**PRUEBA, "razones_lluvia.json": {}, "calidad_datos.json": {}})
    r = de(con(salto), "corrientes")
    assert "iguazu" in ids(r) and not [i for i in ids(r) if i.startswith("lluvia")] and r["data"] == []


def test_un_archivo_roto_no_frena_la_pagina_ni_a_las_otras_causas(archivos):
    d = copy.deepcopy(PRUEBA)
    del d["razones.json"]["causes"]["iguazu"]["when"]
    archivos(d)
    (rz.CARPETA / "calidad_datos.json").write_text("{esto no es json", "utf-8")
    r = de(con(salto), "corrientes")
    assert "iguazu" not in ids(r) and "yacyreta" in ids(r) and r["data"] == []


def test_cada_causa_solo_si_hoy_pasa_lo_mismo(archivos):
    assert "iguazu" not in ids(de(con(), "corrientes"))  # sin salto
    assert "iguazu" not in ids(de(con(lambda i: salto(i, 1000, 1900)), "corrientes"))  # saltó, pero no pasa el piso
    poca = lambda i: i["series"]["q_yacyreta_out"].update(points=[[d, 24000] for d, _ in i["series"]["q_yacyreta_out"]["points"]])  # noqa: E731
    assert "yacyreta" not in ids(de(con(lambda i: (salto(i), poca(i))), "corrientes"))
    arriba = lambda i: i["series"]["h_concepcion"].update(points=[[d, 9 + .1 * k] for k, (d, _) in enumerate(i["series"]["h_concepcion"]["points"])])  # noqa: E731
    e = con(lambda i: (salto(i), arriba(i)))
    assert not [c for c in de(e, "corrientes")["causes"] if c["id"] == "paraguay" and c["pct"]] and de(e, "formosa") is None


VIAJES = (lambda n: 4, date(2027, 1, 8))


def test_un_dato_viejo_no_cuenta():
    S = {"q_andresito": {"points": [["2026-12-20", 1500], ["2026-12-21", 3000]]}}
    x = PRUEBA["razones.json"]["causes"]["iguazu"]
    assert rz.iguazu(S, HOY, x, *VIAJES) is None and rz.iguazu(S, date(2026, 12, 22), x, *VIAJES)["pct"] == 69


def test_a_itati_no_le_llega_el_paraguay(archivos):
    r = de(con(salto), "itati")
    assert "paraguay" not in ids(r) and "yacyreta" in ids(r)


def test_lo_que_llega_tarde_no_explica_la_fecha():
    x = PRUEBA["razones.json"]["causes"]["iguazu"]
    S = lambda d: {"q_andresito": {"points": [[f"2026-12-{d - 1}", 1500], [f"2026-12-{d}", 3000]]}}  # noqa: E731
    a, b = rz.iguazu(S(28), HOY, x, *VIAJES), rz.iguazu(S(29), date(2026, 12, 29), x, *VIAJES)
    assert a["late"] is False and "no explica" not in a["how"]  # 4/1 + 4 días = 8/1
    assert b["late"] is True and "Llegaría desde el 9/1: no explica lo del 8/1" in b["how"]


def test_lo_que_va_en_contra_se_ve(archivos):
    mucha = {"resto": 2, "iguazu": 9, "iguazu_afluente": 9, "misiones": 9}
    e = hacer(lambda i: servicios(i, mucha))
    r = de(e, "corrientes")
    contra = {c["id"]: c for c in r["causes"] if c["dir"] == "sube"}
    assert contra["paraguay"]["pct"] == 93 and "todavía sube" in contra["paraguay"]["text"] and contra["lluvia_iguazu_misiones"]["tag"] == "Previsto"
    archivos({k: v for k, v in PRUEBA.items() if k != "razones.json"})
    solo = [c for c in de(hacer(lambda i: servicios(i, mucha)), "corrientes")["causes"] if c["id"] == "paraguay"]
    assert len(solo) == 1 and solo[0]["tag"] == "Medido" and solo[0]["dir"] == "sube"
    d = copy.deepcopy(PRUEBA)
    d["razones_lluvia.json"]["regions"].append({"id": "lluvia_iguazu_misiones", "name": "el Iguazú y Misiones", "zones": ["iguazu", "misiones"], "cities": ["corrientes"], "days": 7, "bands": [{"from_mm": 0, "to_mm": 200, "max_mm": 100, **med(82)}]})
    archivos(d)
    x = [c for c in de(hacer(lambda i: servicios(i, mucha)), "corrientes")["causes"] if c["id"] == "lluvia_iguazu_misiones"]
    assert len(x) == 1 and x[0]["pct"] == 82 and x[0]["dir"] == "sube" and "no llovería más de 100 mm" in x[0]["text"]


def test_se_dice_cuanto_pasa_sin_mirar_la_causa():
    assert "Sin mirar esto: 78, así que agrega poco." in rz.medida({**med(82), "usual": {"pct": 78}})["how"]
    assert "agrega poco" not in rz.medida({**med(82), "usual": {"pct": 60}})["how"]


def test_cada_causa_es_corta(archivos):
    for i in ("corrientes", "paso_patria", "itati", "formosa"):
        assert all(len(c["text"]) <= 100 for c in de(con(salto), i)["causes"])


def test_si_no_baja_no_hay_seccion(archivos):
    sube = lambda i: i["series"]["q_itaipu_out"].update(points=[[d, 20000 + 900 * k] for k, (d, _) in enumerate(i["series"]["q_itaipu_out"]["points"])])  # noqa: E731
    e = con(sube)
    c = next(c for c in e["cities"] if c["id"] == "corrientes")
    assert c["fall"]["agree"] is None and c["fall"]["evidence"] is None


@pytest.mark.parametrize("i", ("formosa", "clorinda", "asuncion"))
def test_en_el_paraguay_no_se_dice_bajaria(archivos, i):
    r = de(con(), i)
    assert "subiría menos" in r["claim"] and "bajaría" not in r["claim"] and r["causes"][0]["pct"] is None
    d = copy.deepcopy(PRUEBA)
    d["razones.json"]["causes"]["paraguay"]["cities"][i] = med(79)
    archivos(d)
    assert de(con(), i) is None  # menos de 8 de cada 10


def test_vale_el_mas_bajo_y_lo_flojo_no_se_escribe():
    k = rz.medida(med(81, 82, 69))
    assert k["pct"] == 69 and "81 de 100" in k["how"] and "Esta crecida: 69 (" in k["how"]
    k = rz.medida(med(93, 95, 20, 4))
    assert k["pct"] == 93 and k["this_flood_pct"] is None and "solo 4 días" in k["how"]
    assert rz.medida(med(100))["pct"] == 95 and "Nunca ponemos más de 95 %" in rz.medida(med(100))["how"]
    assert rz.medida(med(90, temporadas=4)) is None and "pocas temporadas" in rz.medida(med(90, temporadas=5))["how"]
    assert rz.medida(None) is None and rz.medida({"others": {"pct": 90}}) is None
    assert "Probamos 3 cortes" in rz.medida({**med(90), "cuts_tried": 3})["how"]
    assert rz.causa("x", "baja", "t", "h", med(59)) is None and rz.causa("x", "baja", "t", "h", med(60))["pct"] == 60


def test_la_lluvia_usa_la_franja_de_hoy_y_solo_servicios_medidos():
    z = PRUEBA["razones_lluvia.json"]["regions"][0]
    base = lambda mm, por=("noaa", "noruega"): {"tributaries": [{"id": i, "area_km2": 10, "next7": {"normal_mm": 50}} for i in z["zones"]], "rain_check": {"zones": {i: {"7": {"best_mm": mm, "best_by": list(por)}} for i in z["zones"]}}}  # noqa: E731
    assert "no llovería más de 45 mm en 7 días" in rz.lluvia(z, base(14))["text"]  # para arriba, de 5 en 5
    assert "no llovería más de 70 mm" in rz.lluvia(z, base(40))["text"]
    assert rz.lluvia(z, base(60)) is None and rz.lluvia(z, base(59))["dir"] == "sube" and rz.lluvia(z, base(14))["dir"] == "lluvia" and rz.lluvia(z, base(14, ["open_meteo"])) is None and rz.lluvia(z, {"tributaries": base(1)["tributaries"], "rain_check": None}) is None


def test_ningun_numero_de_prueba_llega_a_la_pagina():
    for f in PRUEBA:
        p = RAIZ / "data" / f
        assert not p.exists() or MARCA not in p.read_text("utf-8")


def test_la_seccion_en_la_pagina():
    assert HTML.index('id="baja"') < HTML.index('id="razones"') < HTML.index('id="hitos"')
    v = JS[JS.index("function razones(c)"):JS.index("let razonesDe")]
    assert '!r ? ""' in v and "<details" in v and "<summary>" in v  # se abre con el teclado, sin programar nada
    arriba = v[v.index("<summary>"):v.index("</summary>")]
    assert "r.claim" in arriba and "r.total_pct" in arriba and "razonesDe === c.id" in v
    assert v.index("grupo(\"Las causas\"") < v.index("grupo(\"En contra\"") < v.index("r.total_text") < v.index("r.margin_text") < v.index("r.if") < v.index("r.data") < v.index("r.unknown")
    assert "#razones:empty{display:none}" in CSS
    for k in ("text", "how", "name", "error_text"):
        assert f"esc(x.{k})" in v
