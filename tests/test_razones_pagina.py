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
    assert {"yacyreta", "paraguay", "lluvia_alto_parana", "lluvia_iguazu_misiones_mas"} <= set(ids(r)) and len(ids(r)) == len(set(ids(r)))
    x = json.loads(rz.acuerdo.ARCHIVO.read_text("utf-8"))["rivers"]["corrientes"]
    assert r["total_pct"] == min(x["both"]["pct"], x["both"]["pct_seasons"], x["this_flood"]["pct"])
    assert "No es un promedio de las causas" in r["total_text"] and "sin mirar nada más: 68, y 62 en esta." in r["total_how"] and f"el recuadro dice {r['total_pct'] // 10} de 10" in r["total_how"]
    assert re.fullmatch(r"El \d+/\d+ el río estaría más bajo que hoy\.", r["claim"]) and [d["name"] for d in r["data"]] == ["h_corrientes", "q_yacyreta_out", "lluvia_medida"] and [d["name"] for d in de(e, "formosa")["data"]] == ["h_formosa", "h_concepcion", "lluvia_medida"]
    t = json.dumps(r, ensure_ascii=False)
    assert not re.search(r"\bva a\b|percentil|residuo|NaN|None|\d\.\d{1,2}(\D|$)", t), t
    for i in ("corrientes", "paso_patria", "itati", "formosa"):
        assert all(len(c["text"]) <= 100 and c["how"] == c["how"].strip() for c in de(e, i)["causes"])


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
    assert next(c for c in r["past"] if c["id"] == "paraguay")["dir"] == "sube"  # lo que va en contra se ve igual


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
    for rango, dice in (([-900, 0, 900], "No quiere decir que baje"), ([-900, -899, -898], "según nuestra curva")):  # si las dos cuentas no coinciden, se dicen las dos
        d["razones.json"]["causes"]["paraguay"]["cities"][i]["high_river_next7_cm"] = rango
        archivos(d)
        assert dice in de(con(), i)["margin_text"]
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
    assert "no llovería más de 45 mm en 7 días" in rz.lluvia(z, base(14))[0]["text"]  # para arriba, de 5 en 5
    mas, tope = rz.lluvia(z, base(59))
    assert mas["dir"] == "sube" and mas["tag"] == "Previsto" and "no llovería más de 100 mm" in tope["text"]  # sin medir "más que lo normal", va sin %
    uno, = rz.lluvia({**z, "more": med(64)}, base(59))
    assert uno["pct"] == 64 and "No pasaría de 100 mm: 84 de 100." in uno["how"]
    assert [c["dir"] for c in rz.lluvia(z, base(70))] == ["sube"]  # más que todo lo probado: no hay tope
    assert rz.lluvia(z, base(14, ["open_meteo"])) == [] and rz.lluvia(z, {"tributaries": base(1)["tributaries"], "rain_check": None}) == []


def test_la_lluvia_que_llega_tarde_se_dice(archivos):
    r = de(con(mm=MUCHA), "corrientes")
    c = {c["id"]: c["how"] for c in r["causes"]}
    assert re.search(r"La que caiga desde el \d+/\d+ llegaría después del \d+/1", c["lluvia_iguazu_misiones_mas"])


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


def test_la_seccion_en_la_pagina():
    assert HTML.index('id="baja"') < HTML.index('id="razones"') < HTML.index('id="hitos"')
    v = JS[JS.index("function razones(c)"):JS.index("let razonesDe")]
    assert '!r ? ""' in v and "<details" in v and "<summary>" in v  # se abre con el teclado, sin programar nada
    arriba = v[v.index("<summary>"):v.index("</summary>")]
    assert "r.claim" in arriba and "r.total_pct" in arriba and "razonesDe === c.id" in v
    orden = ['grupo("Ya pasó"', 'grupo("Falta pasar"', 'grupo("Falta pasar, en contra"', "<button", "r.total_text", "r.margin_text", "r.if.map", "r.data.map", "r.unknown"]
    assert [v.index(x) for x in orden] == sorted(v.index(x) for x in orden)
    assert "#razones:empty{display:none}" in CSS
    for k in ("text", "name", "short"):
        assert f"esc(x.{k})" in v


def test_la_letra_chica_va_toda_detras_de_un_solo_boton():
    v = JS[JS.index("function razones(c)"):JS.index("let razonesDe")]
    assert 'renglon(x.dir, `${esc(x.text)}' in v  # la flecha sale de dir: un renglón escondido no la pierde
    assert v.count("<button") == 1 and v.count("<small") == 1 and '<small class="det">' in v and "aria-expanded" in v and '"Ver cómo se calculó cada una"' in v
    assert "#razones details:not(.ver) .det{display:none}" in CSS
    for k in ("det(x.how)", "det(r.total_how)", "r.margin_how", "det(r.if_how)", "det(x.error_text)", "r.unknown_how"):
        assert k in v, k


def test_a_la_vista_es_corto(archivos):
    e = con(mm=MUCHA)
    for i in (*ABAJO, *ARRIBA):
        r = de(e, i)
        assert sum(c["main"] for c in r["past"]) <= 4 and len(r["if"]) <= 2
        for t in [r["margin_text"], r["unknown"], *r["if"], *(c["text"] for c in r["causes"] + r["past"])]:
            assert t is None or (len(t) <= 100 and t.endswith(".") and not re.search(r"\. [A-ZÁ]", t)), t  # una sola frase
    x = [c["id"] for c in de(e, "corrientes")["past"] if c["main"]]
    assert x == ["itaipu", "iguazu", "paraguay", "lluvia_alto_parana"]


def test_lo_que_va_en_contra_no_queda_detras_del_boton(archivos):
    sube = lambda i: (viene_menos(i), i["series"]["q_yacyreta_out"].update(points=[[d, 20000 * 1.03 ** k] for k, (d, _) in enumerate(i["series"]["q_yacyreta_out"]["points"])]))  # noqa: E731
    r = rz.ya_paso("corrientes", hacer_series(sube), SIN_LLUVIA, date(2026, 12, 28), 8)
    y = next(c for c in r if c["id"] == "yacyreta")
    assert y["dir"] == "sube" and y["main"] and sum(c["main"] for c in r) <= 4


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
    assert "poca agua" in x["text"] and "deducido, no medido" in x["text"] and len(x["text"]) <= 100 and not x["main"]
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
    assert "más alto que lo calculado" in de(e, "corrientes")["margin_how"]
    assert "range_this_flood" in JS and "margin_flood" in JS


def test_cuando_dejaria_de_subir_no_es_cuando_baja(archivos):
    d = {"upstream_peak": "2026-12-26", "upstream_peak_m": 9.7, "from": "2027-01-03", "to": "2027-01-17", "pct": 80, "cases": 20, "seasons": 12, "above_tested": True}
    archivos({"razones.json": MEDIDO})
    viejo = rz.razones_rios.deja_de_subir
    try:
        rz.razones_rios.deja_de_subir = lambda *a: d  # DATO DE PRUEBA
        x = rz.deja_de_subir({}, date(2026, 12, 29), "clorinda", MEDIDO)
        assert x["text"] == "Dejaría de subir, al menos por un tiempo, entre el 3/1 y el 17/1." and x["pct"] == 80 and x["tag"] is None
        assert "nunca estuvo tan alto" in x["warning"] and "Dejar de subir no es bajar." in x["how"] and "9,70" in x["how"]
        d.update(pct=None, cases=6)
        assert rz.deja_de_subir({}, date(2026, 12, 29), "formosa", MEDIDO)["tag"] == "Solo 6 casos"
        r = de(con(), "clorinda")
        assert r["stop"] and r["unknown"] is None and "bajaría" not in json.dumps(r["stop"], ensure_ascii=False)
        d["to"] = "2026-12-29"
        assert rz.deja_de_subir({}, date(2026, 12, 29), "clorinda", MEDIDO) is None  # una fecha que ya pasó no se dice
    finally:
        rz.razones_rios.deja_de_subir = viejo
    assert "reasons.stop" not in JS and JS.count("r.stop") == 2  # solo en el desplegable


def test_mas_alto_que_lo_medido_se_avisa_tambien_cerrada(archivos):
    hoy, S = date(2026, 12, 29), lambda h: {"h_clorinda": {"points": [["2026-12-29T00:00:00-03:00", h]]}}
    aviso = "Medido con el río más bajo que ahora."
    assert rz.mas_alto("clorinda", S(9.64), hoy) == aviso and rz.mas_alto("clorinda", S(9.22), hoy) is None  # 9,22 en 1983
    assert rz.mas_alto("clorinda", {}, hoy) is None
    e = con(lambda i: (viene_menos(i), i["series"]["h_clorinda"]["points"][-1].__setitem__(1, 9.64)))
    assert all("medido con el río más bajo" in c["text"] for c in (de(e, "corrientes") or {"causes": []})["causes"] if c["id"] == "paraguay")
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
    assert JS.count('data-hoja="pruebas"') == 1 and '${pb.reasons ? "" : PRUEBAS}' in JS and 'r.unknown_how) + PRUEBAS + "</details>"' in JS
    assert JS.count('".ab[aria-expanded]"') == 2  # y no se mezcla con "Ver cómo se calculó cada una"
