"""¿Por qué bajaría? Las pruebas: qué está medido, qué va en contra, cuánto depende de la lluvia y qué dice el INA."""
import copy
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import contraprueba as cp  # noqa: E402
import cuenca as cu  # noqa: E402
import evidencia as ev  # noqa: E402
import fetch_and_balance as fb  # noqa: E402
from estado import construir  # noqa: E402
from reglas import REGLAS  # noqa: E402

INS, CAL = (json.loads((RAIZ / f).read_text("utf-8")) for f in ("tests/insumos_cuenta.json", "data/calibracion.json"))
AHORA = datetime.fromisoformat("2026-12-29T14:00:00-03:00")
PARANA, PARAGUAY = ("corrientes", "paso_patria", "itati"), ("asuncion", "clorinda", "formosa")


def servicios(ins, mm):
    """Lluvia prevista por la NOAA y MET Noruega: los mismos mm por día en todas las zonas, o por zona."""
    import servicios_lluvia as sl
    de = lambda z: mm.get(z, mm["resto"]) if isinstance(mm, dict) else mm  # noqa: E731
    z = {k: {(date(2026, 12, 29) + timedelta(days=j)).isoformat(): de(k) for j in range(0, 9)} for k in sl.zonas()}
    ins["lluvia_servicios"] = {"at": "2026-12-29T12:00-03:00", "at_by": {"noaa": "2026-12-29T12:00-03:00", "noruega": "2026-12-29T12:00-03:00"}, "mm": {"noaa": z, "noruega": z}}


def hacer(cambiar=lambda i: None):
    ins = copy.deepcopy(INS)
    cambiar(ins)
    return construir(ins, CAL, AHORA)


def de(e, i):
    return next(c for c in e["cities"] if c["id"] == i)["fall"]["evidence"]


POCA = hacer(lambda i: servicios(i, 2))
textos = lambda x: " ".join(l["text"] for l in x["lines"])  # noqa: E731, E741


def test_cumple_el_esquema():
    fb.validar(json.loads(json.dumps(POCA)))


def test_cuatro_lineas_en_orden_y_solo_si_las_dos_cuentas_coinciden():
    assert [x["id"] for x in de(POCA, "corrientes")["lines"]] == ["medido", "en_contra", "lluvia", "ina"]
    e = hacer(lambda i: [i["series"].pop(k) for k in ("q_itaipu_out",)])
    assert all(de(e, c) is None for c in PARANA)
    for c in PARANA:
        assert de(POCA, c)["kind"] == "baja" and de(POCA, c)["date"] == next(x for x in POCA["cities"] if x["id"] == c)["fall"]["agree"]["date"]


@pytest.mark.parametrize("i", PARANA)
def test_los_dias_de_llegada_salen_de_lo_medido(i):
    m, dias = de(POCA, i)["measured"], cp.llegada("itaipu", i, 8.3)
    assert [(date.fromisoformat(m[k]) - date.fromisoformat(m["last"])).days for k in ("all_until", "some_until")] == dias


def test_dice_cuales_bajan_cuales_suben_y_que_no_se_sabe():
    r = {x["id"]: x for x in de(POCA, "corrientes")["rivers"]}
    assert r["iguazu"]["trend"] == "menos" and r["paraguay"]["trend"] == "más" and r["paraguay"]["unit"] == "m"
    for k in ("bermejo", "pilcomayo"):
        assert r[k]["measured"] is False and r[k]["trend"] is None and r[k]["to"] is None and "no sabemos cuánta agua trae" in r[k]["note"]
    assert "el Pilcomayo y el Bermejo" in de(POCA, "corrientes")["unknown"]
    assert "no se suma aparte" in r["paranaiba"]["note"] and r["paranaiba"]["arrives"] is None
    assert not {"paraguay", "bermejo", "pilcomayo"} & {x["id"] for x in de(POCA, "itati")["rivers"]}  # esos ríos desembocan más abajo
    assert "Paraguay" not in textos(de(POCA, "itati"))


def test_si_un_rio_de_brasil_sube_se_dice():
    def sube(i):
        i["series"]["q_ivai"] = {**i["series"]["q_af_paranapanema"], "points": [[f"2026-12-{d}", 1000 + 100 * d] for d in range(10, 28)]}
    x = de(hacer(sube), "itati")
    assert next(r for r in x["rivers"] if r["id"] == "ivai")["trend"] == "más"
    assert next(t["text"] for t in x["lines"] if t["id"] == "en_contra") == "Trae más agua que hace una semana: el Ivaí."


def test_el_doble_de_lluvia_es_en_todos_los_dias():
    """Antes se duplicaban solo los primeros 7 días y la frase hablaba del día 10: decía 14 cm y eran 21."""
    c = cu.Cuenca(INS, INS["series"], date(2026, 12, 28))
    doble = copy.copy(c)
    doble.futuro = {k: [2 * x for x in v] for k, v in c.futuro.items()}
    assert c.sendas("corrientes", lluvia_x=2)["paths"]["normal"][:17] == pytest.approx(doble.sendas("corrientes")["paths"]["normal"][:17])


def test_mas_lluvia_nunca_da_menos_rio_y_la_frase_dice_lo_que_dio():
    for i in PARANA:
        x = de(POCA, i)
        s = x["if_rain"]
        assert s["none_cm"] <= s["forecast_cm"] <= s["double_cm"]
        baja = s["double_cm"] <= -REGLAS["acuerdo"]["baja_cm"]
        assert ("igual bajaría" in textos(x)) == (baja and s["double_sure"])  # se afirma solo si el margen no llega a cero
        assert ("bajaría poco o nada" in textos(x)) == (baja and not s["double_sure"]) and ("ya no bajaría" in textos(x)) == (not baja)


def test_un_acierto_de_menos_de_8_no_se_escribe(monkeypatch, tmp_path):
    assert "8 de cada 10" in textos(de(POCA, "corrientes"))
    d = json.loads(ev.ARCHIVO.read_text("utf-8"))
    d["rain"]["little"]["of_10"] = d["rain"]["double"]["of_10"] = d["itaipu"]["of_10"] = 7
    (tmp_path / "e.json").write_text(json.dumps(d), "utf-8")
    monkeypatch.setattr(ev, "ARCHIVO", tmp_path / "e.json")
    x = de(hacer(lambda i: servicios(i, 3)), "corrientes")
    assert "de cada 10" not in json.dumps({**x, "reasons": None}, ensure_ascii=False) and x["rain"]["of_10"] is None and x["rain"]["mm"] == 21


def test_el_acierto_es_de_poca_lluvia_y_de_los_servicios_medidos():
    mucha = de(hacer(lambda i: servicios(i, 20)), "corrientes")["rain"]
    assert mucha["of_10"] is None and "más lluvia que lo normal" in mucha["text"]
    sin = de(hacer(), "corrientes")  # sin la NOAA ni MET Noruega: el acierto no se midió con Open-Meteo
    assert sin["rain"] is None
    assert "lluvia" not in [x["id"] for x in sin["lines"] + sin["short"]] and "comparar" not in json.dumps(sin, ensure_ascii=False)  # sin previsión comparable, ese renglón no sale


def test_si_mas_cerca_llueve_de_mas_se_ve():
    x = de(hacer(lambda i: servicios(i, {"resto": 2, "misiones": 15, "iguazu_afluente": 15})), "itati")
    assert "en el Iguazú y Misiones, más que lo normal: 105 mm" in next(t["text"] for t in x["lines"] if t["id"] == "lluvia")


def test_el_ina_con_el_mismo_dia_y_si_no_coincide_se_dice():
    x = de(POCA, "corrientes")["ina"]
    curva = {p["date"]: p["level_m"] for p in next(c for c in POCA["cities"] if c["id"] == "corrientes")["own"]["points"]}
    assert x["points"] and all(p["own_m"] == curva[p["date"]] and p["diff_cm"] == round((p["own_m"] - p["ina_m"]) * 100) for p in x["points"])
    otro = de(POCA, "itati")["ina"]
    assert otro["text"].startswith("El INA no da alturas para Itatí. Para Corrientes") and all(p["own_m"] is None for p in otro["points"])

    def al_reves(i):
        i["forecast_ina"]["points"][-1]["level_m"] = 9.0
    x = de(hacer(al_reves), "corrientes")
    assert not x["ina"]["agrees"] and "no calcula una baja" in textos(x) and x["lines"][-1]["tone"] == "sube"


@pytest.mark.parametrize("i", PARAGUAY)
def test_paraguay_no_promete_que_baja(i):
    x = de(POCA, i)
    assert x["kind"] == "paraguay" and "En Concepción, río arriba, el Paraguay ya baja: 16 cm desde el 25/12." in textos(x)
    assert "No sabemos qué día empezaría a bajar acá" in textos(x) and "Itaipú" not in textos(x)
    over = next(c for c in POCA["cities"] if c["id"] == i)["fall"]["over"]
    assert x["number_ok"] == (x["number_text"] is None) and (not over or not x["number_ok"])


def test_sin_datos_no_se_inventa_y_la_pagina_sale():
    e = hacer(lambda i: [i.pop(k, None) for k in ("forecast_ina", "lluvia_afluentes", "outlook_ina")] and [i["series"].pop(k, None) for k in ("q_andresito", "h_concepcion", "q_af_iguazu")])
    fb.validar(json.loads(json.dumps(e)))
    assert not re.search(r"None|nan", " ".join(textos(c["fall"]["evidence"]) for c in e["cities"] if c["fall"].get("evidence")))


def test_renglones_cortos():
    for c in POCA["cities"]:
        x = c["fall"].get("evidence")
        for r in x["short"] if x else ():
            assert len(f"{r['head']}: {r['text']}") <= ev.R["renglon_letras"], r
    x = de(POCA, "corrientes")
    assert x["title"] == "¿Por qué bajaría?" and "medido" not in [r["id"] for r in x["short"]] or "Itaipú" in x["short"][0]["text"] or "Iguazú" in x["short"][0]["text"]
    assert {"en_contra", "lluvia", "ina"} <= {r["id"] for r in x["short"]}


def test_calcula_parecido_solo_si_se_parece():
    ina = lambda e, c="corrientes": next(r for r in de(e, c)["short"] if r["id"] == "ina")  # noqa: E731
    curva = {p["date"]: p["level_m"] for p in next(c for c in POCA["cities"] if c["id"] == "corrientes")["own"]["points"]}

    def poner(cm):
        def f(i):
            servicios(i, 2)
            for p in i["forecast_ina"]["points"]:
                if p["date"] in curva:
                    p["level_m"] = round(curva[p["date"]] + cm / 100, 2)
        return f
    assert ina(hacer(poner(-10)))["head"] == "El INA calcula parecido"
    assert ina(hacer(poner(-60)))["head"] == "El INA también calcula que baja, pero otra altura"
    assert ina(hacer(poner(90)))["head"] == "El INA calcula otra cosa"
    assert ina(POCA, "itati")["head"] == "El INA, para Corrientes"


@pytest.mark.parametrize("i", PARAGUAY)
def test_por_que_sigue_subiendo(i):
    x = de(POCA, i)
    r = {s["id"]: s for s in x["short"]}
    assert x["title"] == "¿Por qué sigue subiendo?" and list(r) == ["medido", "en_camino", "a_favor", "lluvia"]
    assert r["en_camino"]["head"] == "Deducido, no medido" and r["medido"]["dir"] == "sube" and r["a_favor"]["dir"] == "baja"


def test_el_tope_solo_si_se_cumple_8_de_cada_10():
    from certeza import TOPE
    p = {c["id"]: c["fall"].get("peak") for c in POCA["cities"]}
    for i in PARANA:
        x = TOPE[i]["principal"]["sobre"]
        assert min(v["pct"] for v in (x["all"], x["high_paraguay"])) >= 80 and x["this_flood"]["passed"] <= .2 * x["this_flood"]["days"]
    for i in ("corrientes", "paso_patria"):
        assert p[i]["top8_m"] == pytest.approx(p[i]["level_m"] + TOPE[i]["principal"]["sobre"]["extra_cm"] / 100, abs=.011)
    assert all(p[i]["top8_m"] is None for i in ("itati", *PARAGUAY))


def test_como_se_escribe():
    for c in POCA["cities"]:
        if c["fall"].get("evidence"):
            t = json.dumps(c["fall"]["evidence"], ensure_ascii=False)
            assert not re.search(r"va a bajar|van a bajar|bajará|\bayer\b|None|nan\b|percentil|residuo", t), t
