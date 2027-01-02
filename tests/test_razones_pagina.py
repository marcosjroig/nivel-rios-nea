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
MARCA = "DATO DE PRUEBA"


def med(pct, pct_t=None, esta=None, dias=20, temporadas=12):
    return {"others": {"days": 100, "seasons": temporadas, "pct": pct, "pct_seasons": pct_t or pct}, "this_flood": None if esta is None else {"days": dias, "pct": esta}}


MEDIDO = json.loads((RAIZ / "data" / "razones.json").read_text("utf-8"))  # lo medido por el hidrólogo: no cambia con el día
ZONAS = {"alto": ["paranaiba", "grande", "tiete", "paranapanema", "ivai_piquiri"], "cerca": ["iguazu", "misiones"], "py": ["norte_paraguay", "chaco", "asuncion_central"]}
ABAJO, ARRIBA = ["corrientes", "paso_patria", "itati"], ["asuncion", "clorinda", "formosa"]
PRUEBA = {
    "razones.json": MEDIDO,
    "razones_lluvia.json": {"note": MARCA, "regions": [
        {"id": "lluvia_alto_parana", "name": "el Alto Paraná", "zones": ZONAS["alto"], "cities": ABAJO, "days": 7, "bands": [{"from_mm": 0, "to_mm": 20, "max_mm": 41, **med(85)}, {"from_mm": 20, "to_mm": 60, "times": 1.5, "plus_mm": 10, **med(84)}]},
        {"id": "lluvia_iguazu_misiones", "name": "el Iguazú y Misiones", "zones": ZONAS["cerca"], "cities": ABAJO, "days": 7, "bands": [{"from_mm": 0, "to_mm": 200, "max_mm": 100, **med(82)}], "more": med(64, 75, 86)},
        {"id": "lluvia_paraguay", "name": "el Paraguay río arriba (Chaco)", "zones": ZONAS["py"], "cities": ARRIBA, "days": 7, "bands": [{"from_mm": 0, "to_mm": 60, "max_mm": 60, **med(85)}], "more": med(53)}]},
    "calidad_datos.json": {"note": MARCA, "sources": [{"id": i, "name": i, "error_text": "texto de prueba"} for i in ("h_corrientes", "h_formosa", "h_rosario", "h_concepcion", "q_yacyreta_out", "q_brasil", "lluvia_medida")]},
}
MUCHA = {"resto": 2, "iguazu": 9, "iguazu_afluente": 9, "misiones": 9}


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


def viene_menos(ins):
    """Las series de Brasil que faltan en los datos guardados, bajando: así se puede hacer la cuenta de los ríos."""
    dias = [d for d, _ in ins["series"]["q_yacyreta_out"]["points"]]
    for c, desde in rz.razones_rios.SERIES.items():
        if desde not in ins["series"]:
            ins["series"][desde] = {**ins["series"]["q_itaipu_out"], "points": [[d, 9000 - 150 * k] for k, d in enumerate(dias)]}


def de(e, i):
    return next(c for c in e["cities"] if c["id"] == i)["fall"]["evidence"]["reasons"]


def con(cambiar=viene_menos, mm=2):
    return hacer(lambda i: (servicios(i, mm), cambiar(i)))


def hacer_series(cambiar):
    from test_evidencia import INS
    i = copy.deepcopy(INS)
    cambiar(i)
    return i["series"]


class SIN_LLUVIA:
    caida = staticmethod(lambda ids: None)


def ids(r):
    return [c["id"] for c in r["causes"]]


def test_todo_junto_cumple_el_esquema_y_el_total_se_mide_solo(archivos):
    e = con(mm=MUCHA)
    fb.validar(json.loads(json.dumps(e)))
    r = de(e, "corrientes")
    assert {"yacyreta", "paraguay", "lluvia_alto_parana", "lluvia_iguazu_misiones"} <= set(ids(r)) and len(ids(r)) == len(set(ids(r)))
    x = json.loads(rz.acuerdo.ARCHIVO.read_text("utf-8"))["rivers"]["corrientes"]
    assert r["total_pct"] == min(x["both"]["pct"], x["both"]["pct_seasons"], x["this_flood"]["pct"])
    for i in (*ABAJO, *ARRIBA):  # lo que pidió Marcos: el % final es el promedio de los % que se ven
        k = de(e, i)
        p = [c["pct"] for c in k["causes"] if c["pct"] is not None]
        assert len(p) > 1 and k["average_of"] == len(p) and k["pct"] == sum(p) // len(p)
    assert "86 de cada 100" in r["check_text"] and "sin mirar nada más: 68, y 62 en esta." in r["total_how"]
    assert re.fullmatch(r"El \d+/\d+ el río estaría más bajo que hoy\.", r["claim"]) and [d["name"] for d in r["data"]] == ["h_corrientes", "q_yacyreta_out", "lluvia_medida"] and [d["name"] for d in de(e, "formosa")["data"]] == ["h_formosa", "h_concepcion", "lluvia_medida"]
    t = json.dumps(r, ensure_ascii=False)
    assert not re.search(r"\bva a\b|percentil|residuo|NaN|None|\d\.\d{1,2}(\D|$)", t), t
    for i in ("corrientes", "paso_patria", "itati", "formosa"):
        assert all(len(c["text"]) <= 60 and len(c["why"]) <= 170 and len(c["proof"]) <= 200 and not re.search("temporada|Otros años", c["why"] + c["proof"]) and c["how"] == c["how"].strip() for c in de(e, i)["causes"])


def test_sin_archivos_no_hay_seccion_y_con_uno_sale_esa_parte(archivos):
    archivos({})
    e = con()
    fb.validar(json.loads(json.dumps(e)))
    assert de(e, "corrientes") is None and de(e, "formosa") is None
    archivos({"razones.json": MEDIDO})
    r = de(con(), "corrientes")
    assert "yacyreta" in ids(r) and not [i for i in ids(r) if i.startswith("lluvia")] and r["data"] == []
    archivos({"razones_lluvia.json": PRUEBA["razones_lluvia.json"]})
    r = de(con(), "corrientes")
    assert "lluvia_alto_parana" in ids(r) and "yacyreta" not in ids(r)
    assert next(c for c in r["past"] if c["id"] == "paraguay")["dir"] == "sube"


def test_un_archivo_roto_no_frena_la_pagina_ni_a_las_otras_causas(archivos):
    d = copy.deepcopy(PRUEBA)
    del d["razones.json"]["causes"]["paraguay"]["when"]
    del d["razones_lluvia.json"]["regions"][0]["zones"]
    archivos(d)
    (rz.CARPETA / "calidad_datos.json").write_text("{esto no es json", "utf-8")
    r = de(con(), "corrientes")
    assert "lluvia_iguazu_misiones" in ids(r) and "lluvia_alto_parana" not in ids(r) and r["data"] == []


def test_el_iguazu_que_no_se_sabe_se_dice_y_no_es_causa(archivos):
    r = de(con(), "corrientes")
    assert "iguazu" not in ids(r) and "No sabemos si del Iguazú llegará menos agua" in r["unknown"] and "Pilcomayo" in r["unknown"]


def test_a_itati_no_le_llega_el_paraguay(archivos):
    r = de(con(), "itati")
    assert "paraguay" not in ids(r) and "Medido para Corrientes." in next(c["how"] for c in r["causes"] if c["id"] == "yacyreta")


def test_si_no_baja_no_hay_seccion(archivos):
    sube = lambda i: i["series"]["q_itaipu_out"].update(points=[[d, 20000 + 900 * k] for k, (d, _) in enumerate(i["series"]["q_itaipu_out"]["points"])])  # noqa: E731
    c = next(c for c in con(sube)["cities"] if c["id"] == "corrientes")
    assert c["fall"]["agree"] is None and c["fall"]["evidence"] is None


@pytest.mark.parametrize("i", ARRIBA)
def test_en_el_paraguay_no_se_dice_bajaria(archivos, i):
    r = de(con(), i)
    assert "subiría menos" in r["claim"] and "bajaría" not in r["claim"] and [c["id"] for c in r["past"]][:2] == ["altura", "concepcion"] and r["margin_text"]
    d = copy.deepcopy(PRUEBA)
    for alto in (900, -898):  # si las dos cuentas no coinciden, se dice la más alta
        d["razones.json"]["causes"]["paraguay"]["cities"][i]["high_river_next7_cm"] = [-900, -899, alto]
        archivos(d)
        e = con()
        c = next(c for c in e["cities"] if c["id"] == i)
        p, h = next(p for p in c["own"]["points"] if (date.fromisoformat(p["date"]) - date.fromisoformat(c["observed"][-1]["date"])).days == 7), c["observed"][-1]["level_m"]
        assert f"Puede llegar a {rz.metros(max(p['high_m'], h + alto / 100))} m: preparate para eso." in de(e, i)["margin_text"]
    d["razones.json"]["causes"]["paraguay"]["cities"][i] = med(79)
    archivos(d)
    assert de(con(), i) is None  # menos de 8 de cada 10
    archivos(PRUEBA)
    arriba = lambda s: s["series"]["h_concepcion"].update(points=[[d, 9 + .1 * k] for k, (d, _) in enumerate(s["series"]["h_concepcion"]["points"])])  # noqa: E731
    assert de(con(arriba), i) is None  # río arriba no baja: hoy no pasa lo que se midió


def test_vale_el_mas_bajo_y_lo_flojo_no_se_escribe():
    k = rz.medida(med(81, 82, 69))
    assert k["pct"] == 69 and "81 de 100" in k["how"] and "Esta crecida: 69 (" in k["how"]
    k = rz.medida(med(93, 95, 20, 4))
    assert k["pct"] == 93 and k["this_flood_pct"] is None and "solo 4 días" in k["how"]
    assert rz.medida(med(100))["pct"] == 95 and "Nunca ponemos más de 95 %" in rz.medida(med(100))["how"]
    assert rz.medida(med(90, temporadas=2)) is None and "solo 4 temporadas" in rz.medida(med(90, temporadas=4))["how"]
    assert rz.medida(None) is None and rz.medida({"others": {"pct": 90}}) is None
    assert rz.causa("x", "baja", "t", "h", med(59)) is None and rz.causa("x", "baja", "t", "h", med(60))["pct"] == 60


def test_se_dice_cuanto_pasa_sin_mirar_la_causa():
    f = lambda a, b: rz.medida({**med(96, 98, 88), "without_condition": med(a, a, b)})["how"]  # noqa: E731
    assert "Sin mirar esto: 78, y 53 en esta." in f(78, 53) and "Sin mirar esto: 78, y 85 en esta, así que agrega poco." in f(78, 85)  # se compara con el mismo grupo que dio el más bajo


def test_la_lluvia_usa_la_franja_de_hoy_y_solo_servicios_medidos():
    z = PRUEBA["razones_lluvia.json"]["regions"][0]
    base = lambda mm, por=("noaa", "noruega"): {"tributaries": [{"id": i, "area_km2": 10, "next7": {"normal_mm": 50}} for i in z["zones"]], "rain_check": {"zones": {i: {"7": {"best_mm": mm, "best_by": list(por)}} for i in z["zones"]}}}  # noqa: E731
    assert "no más de 45 mm" in rz.lluvia(z, base(14))[0]["text"]  # para arriba, de 5 en 5
    uno, = rz.lluvia({**z, "more": med(64)}, base(59))
    assert uno["dir"] == "sube" and uno["pct"] == 84 and "no más de 100 mm" in uno["text"] and "juega en contra" in uno["why"] and "Que llueva más que lo normal: 64 de 100." in uno["how"]
    mas, = rz.lluvia({**z, "more": med(64)}, base(70))
    assert mas["pct"] is None and mas["tag"] == "En contra"  # sin tope medido no lleva %: subiría el promedio con algo que va en contra
    assert [c["dir"] for c in rz.lluvia(z, base(70))] == ["sube"]  # más que todo lo probado: no hay tope
    assert rz.lluvia(z, base(14, ["open_meteo"])) == [] and rz.lluvia(z, {"tributaries": base(1)["tributaries"], "rain_check": None}) == []


def test_la_lluvia_que_llega_tarde_se_dice(archivos):
    r = de(con(mm=MUCHA), "corrientes")
    c = {c["id"]: c["how"] for c in r["causes"]}
    assert re.search(r"La que caiga desde el \d+/\d+ llegaría después del \d+/1", c["lluvia_iguazu_misiones"])


def test_lo_que_ya_paso_va_aparte_con_fecha_y_sin_porcentaje(archivos):
    r = de(con(), "corrientes")
    x = {c["id"]: c for c in r["past"]}
    assert {"itaipu", "yacyreta", "paraguay", "lluvia_alto_parana", "lluvia_iguazu_misiones"} <= set(x)
    for c in x.values():
        assert "pct" not in c and re.search(r"\d+/\d+", c["text"]) and "%" not in c["text"] and "seguro" not in c["text"] + c["how"] and len(c["text"]) <= 100
    assert [c["id"] for c in r["past"]][:3] == ["arriba", "itaipu", "yacyreta"] and all("llegaría entre" in (x[i]["text"] + x[i]["how"]).lower() for i in ("arriba", "itaipu", "yacyreta"))  # el caudal medido va primero
    assert "Tarda 6 días o más" in x["lluvia_alto_parana"]["how"]  # nunca el tiempo de Misiones
    assert "estimada, no medida" in x["lluvia_alto_parana"]["how"] and re.search(r"cayeron \d+ mm del .* \(normal, \d+\)", x["lluvia_alto_parana"]["text"])


def test_si_falta_un_dia_de_lluvia_no_se_rellena():
    from cuenca import Cuenca
    hoy, dia = date(2026, 12, 29), lambda k: (date(2026, 12, 29) - timedelta(days=k)).isoformat()
    zonas = ("iguazu", "misiones")
    ins = {"lluvia_afluentes": {"medida": {i: {dia(k): 3.0 for k in range(3, 130)} for i in zonas}, "prevista": {i: {dia(k): 1.0 for k in range(-3, 9)} for i in zonas}, "prevista_at": "2026-12-30T02:35-03:00"}}  # DATO DE PRUEBA
    c = Cuenca(ins, {}, hoy)
    x = c.caida(zonas)
    assert (x["mm"], x["from"], x["to"], x["measured_to"]) == (4 * 3 + 3, date(2026, 12, 23), hoy, date(2026, 12, 26))
    c.pasado["iguazu"][-3] = None
    assert c.caida(zonas) is None
    c.pasado["iguazu"][-3], c.prevista_at = 1, "2026-12-29T09:00-03:00"
    assert c.caida(zonas)["to"] == date(2026, 12, 28)  # el día que todavía no terminó no pasó todavía


def test_una_sola_lluvia_a_7_dias_en_toda_la_pagina(archivos):
    e = con(mm=5)
    z = e["basin"]["rain_check"]["zones"]
    for t in e["basin"]["tributaries"]:
        assert t["next7"]["mm"] == z["iguazu_afluente" if t["id"] == "iguazu" else t["id"]]["7"]["best_mm"] == 35 and t["next7"]["max5_mm"] <= 35
    assert all(g["next"]["mm"] == 35 for g in e["basin"]["groups"].values())
    assert "35 mm en 7 días" in next(s["text"] for s in next(c for c in e["cities"] if c["id"] == "formosa")["fall"]["evidence"]["short"] if s["id"] == "lluvia")
    a, b = hacer(viene_menos), con()  # los servicios no cambian la altura calculada
    assert [c["own"]["points"] for c in a["cities"]] == [c["own"]["points"] for c in b["cities"]]


def test_ningun_numero_de_prueba_llega_a_la_pagina():
    for f in PRUEBA:
        p = RAIZ / "data" / f
        assert not p.exists() or MARCA not in p.read_text("utf-8")


def test_cada_porcentaje_dice_de_donde_sale():
    e = con(mm=MUCHA)
    for i in (*ABAJO, *ARRIBA):
        for c in de(e, i)["causes"]:
            assert c["why"] and c["proof"], c["id"]
            if c["pct"] is not None:  # el número explicado es el que se muestra
                n = [int(x) for x in re.findall(r"(\d+) de cada 100", c["proof"])]
                assert c["pct"] in n or ("no ponemos más de 95" in c["proof"] and c["pct"] == 95), (c["pct"], c["proof"])
    v = JS[JS.index("function razones(c)"):JS.index("let razonesDe")]
    assert "Por qué ${x.pct}" in v and v.index("x.proof") < v.index("<button") and "÷ ${r.average_of}" in v
    m = {"others": {"days": 50, "seasons": 9, "pct": 96, "pct_seasons": 97}, "this_flood": {"days": 30, "seasons": 1, "pct": 88, "pct_seasons": 88}}
    assert rz.de_donde(m, "{n} días de {a} años.", "Pasó") == "50 días de 9 años. Pasó en 96 de cada 100. En esta crecida, en 88 de cada 100: usamos el más bajo."


def test_el_promedio_y_su_comprobacion():
    c = lambda *p: [{"pct": x} for x in p]  # noqa: E731
    x = rz.cierre(c(95, 88, 92, 81, 86), 86, "Comprobado.")
    assert (x["pct"], x["average_of"], x["check_warning"]) == (88, 5, None)
    assert "no coinciden" in rz.cierre(c(95, 91), 80, "Comprobado.")["check_warning"]
    x = rz.cierre(c(95, None), 80)
    assert (x["pct"], x["average_of"]) == (80, None)  # con uno solo no hay promedio


def test_la_seccion_en_la_pagina():
    assert HTML.index('id="baja"') < HTML.index('id="razones"') < HTML.index('id="hitos"')
    v = JS[JS.index("function razones(c)"):JS.index("let razonesDe")]
    assert '!r ? ""' in v and "<details" in v and "<summary>" in v  # se abre con el teclado, sin programar nada
    arriba = v[v.index("<summary>"):v.index("</summary>")]
    assert "r.claim" in arriba and "r.pct" in arriba and "razonesDe === c.id" in v
    orden = ["r.causes, ...r.against", "Promedio de los", "r.margin_text", "r.risk", "r.base", "<button", "r.total_how", "r.unknown", "r.past.map", "r.data.map", "PRUEBAS"]
    assert [v.index(x) for x in orden] == sorted(v.index(x) for x in orden)
    assert "#razones:empty{display:none}" in CSS and "No es un promedio" not in JS


def test_los_numeros_van_todos_detras_de_un_solo_boton():
    v = JS[JS.index("function razones(c)"):JS.index("let razonesDe")]
    antes, atras = v[:v.index("<button")], v[v.index("<button"):]
    assert v.count("<button") == 1 and "aria-expanded" in v and '"Ver los números"' in v and "#razones details:not(.ver) .num{display:none}" in CSS
    for k in ("x.how", "r.total_how", "r.margin_flood", "r.margin_how", "r.if_how", "x.error_text", "r.unknown_how"):
        assert k in atras and k not in antes, k


def test_a_la_vista_es_corto(archivos):
    e = con(mm=MUCHA)
    for i in (*ABAJO, *ARRIBA):
        r = de(e, i)
        assert len(r["causes"]) + len(r["against"]) <= 7
        for t in [r["risk"], *(c["text"] for c in r["causes"] + r["against"])]:
            assert len(t) <= 115 and t.endswith("."), t
        assert len(r["margin_text"]) <= 150


def test_lo_que_ya_paso_en_contra_se_ve_y_no_se_repite():
    p = [{"id": "yacyreta", "dir": "sube", "text": "a"}, {"id": "lluvia_x", "dir": "sube", "text": "b"}, {"id": "itaipu", "dir": "baja", "text": "c"}]
    assert [x["text"] for x in rz.ya_en_contra(p, [])] == ["a", "b"]
    assert [x["text"] for x in rz.ya_en_contra(p, [{"id": "lluvia_x_mas", "dir": "sube", "why": ""}])] == ["a"]
    assert [x["text"] for x in rz.ya_en_contra(p, [{"id": "yacyreta", "dir": "baja", "why": ""}])] == ["a", "b"]  # una causa a favor no tapa lo que va en contra


def test_no_se_repite_en_ver_las_pruebas():
    v = JS[JS.index("function pruebas(c)"):JS.index("let devolver")]
    assert 'x.reasons ? "" : p(x.if_rain?.text)' in v and "x.unknown && !x.reasons" in v


def con_andes(p, b):
    def f(i):
        viene_menos(i)
        dias = [d for d, _ in i["series"]["h_corrientes"]["points"]]
        for k, v in (("h_pilcomayo", p), ("h_bermejo", b)):
            i["series"][k] = {**i["series"]["h_corrientes"], "points": [[d, v] for d in dias]}
    return con(f)


def test_bermejo_y_pilcomayo_deducidos_no_medidos(archivos):
    e = con_andes(3.17, 3.21)
    fb.validar(json.loads(json.dumps(e)))
    ev_ = next(c for c in e["cities"] if c["id"] == "corrientes")["fall"]["evidence"]
    x = next(c for c in ev_["reasons"]["past"] if c["id"] == "andes")
    assert "poca agua" in x["text"] and "deducido, no medido" in x["text"] and len(x["text"]) <= 100
    assert ev_["unknown"] is None and "Pilcomayo" not in ev_["reasons"]["unknown"]
    assert all("no sabemos cuánta agua" not in r["note"] for r in ev_["rivers"] if r["id"] in ("bermejo", "pilcomayo"))
    assert {t["id"]: bool(t["deduced"]) for t in e["basin"]["tributaries"] if t["id"] in ("bermejo", "pilcomayo")} == {"bermejo": True, "pilcomayo": True}
    alto = con_andes(4.5, 5.5)
    assert "poca agua" not in next(c for c in de(alto, "corrientes")["past"] if c["id"] == "andes")["text"]
    fuera = de(con_andes(3.17, 9.9), "corrientes")  # más alto que lo medido: no se estira la curva
    assert "andes" not in ids({"causes": fuera["past"]}) and "Bermejo" in fuera["unknown"] and "Pilcomayo" not in fuera["unknown"]


def test_el_margen_dice_cuanto_acerto_en_esta_crecida(archivos):
    e, prueba = con(), json.loads(rz.ARCHIVO_PRUEBA.read_text("utf-8"))["cities"]
    for i in (*ABAJO, *ARRIBA):
        pct = prueba[i]["groups"]["this_flood"]["typical"]["7"]["in_range_pct"]
        c = next(c for c in e["cities"] if c["id"] == i)["fall"]
        assert c["certainty"]["range_this_flood"] == pct and f"a 7 días, el rango de la curva acertó {pct} de cada 100 veces" in c["evidence"]["reasons"]["margin_flood"]
    assert "más alto que lo calculado" in de(e, "corrientes")["margin_text"]
    assert "range_this_flood" in JS and "margin_flood" in JS


def test_cuando_dejaria_de_subir_no_es_cuando_baja(archivos):
    d = {"upstream_peak": "2026-12-26", "upstream_peak_m": 9.7, "from": "2027-01-03", "to": "2027-01-17", "pct": 80, "cases": 20, "seasons": 12, "above_tested": True}
    archivos({"razones.json": MEDIDO})
    viejo = rz.razones_rios.deja_de_subir
    try:
        rz.razones_rios.deja_de_subir = lambda *a: d  # DATO DE PRUEBA
        x = rz.deja_de_subir({}, date(2026, 12, 29), "clorinda", MEDIDO)
        assert x["text"] == "Dejaría de subir, por un tiempo, entre el 3/1 y el 17/1." and x["pct"] == 80 and x["tag"] is None
        assert "más tarde" in x["why"] and "nunca estuvo tan alto" in x["how"] and "Dejar de subir no es bajar." in x["how"] and "9,70" in x["how"]
        d.update(pct=None, cases=6)
        assert rz.deja_de_subir({}, date(2026, 12, 29), "formosa", MEDIDO)["tag"] == "Solo 6 casos"
        r = de(con(), "clorinda")
        p = next(c for c in r["causes"] if c["id"] == "deja_de_subir")
        assert r["unknown"] is None and "bajaría" not in json.dumps(p, ensure_ascii=False)
        d["to"] = "2026-12-29"
        assert rz.deja_de_subir({}, date(2026, 12, 29), "clorinda", MEDIDO) is None  # una fecha que ya pasó no se dice
    finally:
        rz.razones_rios.deja_de_subir = viejo
    assert "deja_de_subir" not in JS  # solo en el desplegable, como un cálculo más


def test_mas_alto_que_lo_medido_se_avisa_tambien_cerrada(archivos):
    hoy, S = date(2026, 12, 29), lambda h: {"h_clorinda": {"points": [["2026-12-29T00:00:00-03:00", h]]}}
    aviso = "Medido con el río más bajo que ahora."
    assert rz.mas_alto("clorinda", S(9.64), hoy) == aviso and rz.mas_alto("clorinda", S(9.22), hoy) is None  # 9,22 en 1983
    assert rz.mas_alto("clorinda", {}, hoy) is None
    e = con(lambda i: (viene_menos(i), i["series"]["h_clorinda"]["points"][-1].__setitem__(1, 9.64)))
    assert all("con el río más bajo" in c["why"] for c in (de(e, "corrientes") or {"causes": []})["causes"] if c["id"] == "paraguay")
    f = JS[JS.index("function razones("):JS.index("function verComo(")]
    assert f.index("r.total_warning") < f.index("</summary>")


def test_los_renglones_cortos_no_repiten_y_no_pierden_lo_que_va_en_contra():
    c = [{"id": "en_camino", "dir": "sube", "text": "x"}, {"id": "a_favor", "dir": "baja", "text": "y"}, {"id": "lluvia", "dir": "lluvia", "text": "42 mm. Si llueve el doble, no sabemos si bajaría."}]
    r = {"past": [{"id": "concepcion"}], "causes": [{"id": "lluvia_alto_parana"}]}
    assert rz.sin_repetir(c, None) == c
    x = rz.sin_repetir(c, r)
    assert [s["id"] for s in x] == ["en_camino", "lluvia"] and x[1]["text"] == "si llueve el doble de lo previsto, no sabemos si bajaría."


def test_la_barra_no_da_un_dia_sin_rango_y_el_iguazu_dice_que_mide():
    assert "Empezaría a bajar: ${dia(" not in JS and "parteDelMes(baja)" in JS and "a principios" in JS
    assert "En el mapa es la altura en Puerto Iguazú" in JS


def test_ver_las_pruebas_va_adentro_de_la_seccion():
    """Dos cosas parecidas juntas confundían: con la sección, el botón va adentro y al final; sin ella, no se pierde."""
    assert JS.count('data-hoja="pruebas"') == 1 and '${pb.reasons ? "" : PRUEBAS}' in JS and '+ PRUEBAS + "</div></details>"' in JS
    assert JS.count('".ab[aria-expanded]"') == 2  # y no se mezcla con "Ver los números"
