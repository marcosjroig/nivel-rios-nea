"""La cuenta de la altura y cuánto se le puede creer. Cada prueba sale de un error encontrado al revisar los cálculos."""
import copy
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import bajada  # noqa: E402
import certeza as ce  # noqa: E402
import frase  # noqa: E402
import lluvia as W  # noqa: E402
import motor as m  # noqa: E402
from cuenca import Cuenca  # noqa: E402
from estado import construir  # noqa: E402
from reglas import REGLAS  # noqa: E402

CAL = json.loads((RAIZ / "data/calibracion.json").read_text("utf-8"))
INS = json.loads((RAIZ / "tests/insumos_cuenta.json").read_text("utf-8"))  # nunca los datos del día: las pruebas corren antes de cada actualización
MODELO = json.loads((RAIZ / "data/modelo_lluvia.json").read_text("utf-8"))
HOY = m.parse_t(INS["series"]["h_corrientes"]["points"][-1][0]).astimezone(m.ART).date()


def estado(cambiar=lambda i: None):
    ins = copy.deepcopy(INS)
    cambiar(ins)
    return construir(ins, CAL, datetime.fromisoformat(f"{HOY + timedelta(days=1)}T07:00:00-03:00"))


def ciudad(e, i):
    return next(c for c in e["cities"] if c["id"] == i)


def sin_dias(serie, *atras):
    """Saca de una serie los días que están 'atras' días antes del último dato."""
    dia = lambda t: m.parse_t(t).astimezone(m.ART).date()  # noqa: E731
    fuera = {HOY - timedelta(days=k) for k in atras}
    serie["points"] = [p for p in serie["points"] if dia(p[0]) not in fuera]


# ---------------------------------------------------------------- la cuenta
def test_la_subida_medida_no_se_recorta():
    mod = {"features": ["d:clorinda:0:7", "r:chaco:0:3", "cst"], "horizons": {"7": {"coef": [1, 1, 0], "mean": [0, 0, 0], "sd": [1, 1, 1]}}}
    cuenta = lambda d, r: W.trayectoria(8.0, {"d:clorinda:0:7": d, "r:chaco:0:3": r, "cst": 1.0}, mod, None, 3)[7]  # noqa: E731
    assert cuenta(6, 0) - cuenta(3, 0) == 3 and cuenta(0, 6) == cuenta(0, 3)


@pytest.mark.parametrize("puerto", ["corrientes", "clorinda", "itaibate", "iguazu"])
def test_un_dia_sin_lectura_no_apaga_la_cuenta(puerto):
    base, e = estado(), estado(lambda i: sin_dias(i["series"]["h_" + puerto], 5))
    a, b = ciudad(base, "corrientes")["own"], ciudad(e, "corrientes")["own"]
    assert b["notice"] is None and abs(a["points"][6]["level_m"] - b["points"][6]["level_m"]) < 0.1


def test_si_falta_la_ons_no_desaparece_ninguna_curva():
    def quitar(i):
        for k in list(i["series"]):
            if k.startswith("q_"):
                del i["series"][k]
    e, base = estado(quitar), estado()
    for c in e["cities"]:
        assert [p["level_m"] for p in c["own"]["points"]] == [p["level_m"] for p in ciudad(base, c["id"])["own"]["points"]], c["id"]


def test_si_falta_un_puerto_de_rio_arriba_se_usa_el_respaldo_y_se_dice():
    e = estado(lambda i: i["series"].pop("h_clorinda"))
    for i in ("corrientes", "paso_patria", "formosa"):
        c = ciudad(e, i)
        assert c["own"]["points"] and "menos precisa" in c["own"]["notice"] and "Clorinda" in c["own"]["notice"], i


def test_los_huecos_cortos_se_unen_y_los_largos_no():
    assert W.rellenar([1, None, 3], 4) == [1, 2, 3] and W.rellenar([1, None, None, 4], 1) == [1, None, None, 4] and W.rellenar([None, 1], 4) == [None, 1]


def test_lluvia_que_falta_no_es_cero():
    ins = copy.deepcopy(INS)
    d = (HOY - timedelta(days=3)).isoformat()
    for v in ins["lluvia_afluentes"]["medida"].values():
        v[d] = None
    c = Cuenca(ins, ins["series"], HOY)
    serie = c.lluvias(["parana_medio"], HOY)[0]["parana_medio"]
    assert serie[-4] > 1  # un día típico de diciembre
    assert c.lluvias(["parana_medio"], HOY)[2] >= 1


def test_asuncion_se_alinea_con_clorinda_por_fecha():
    """Copia lo que Clorinda cambia desde la fecha de la lectura de Asunción, no desde la última de Clorinda."""
    e = estado()
    a, c = ciudad(e, "asuncion"), ciudad(e, "clorinda")
    ser = {m.parse_t(t).astimezone(m.ART).date().isoformat(): v for t, v in INS["series"]["h_clorinda"]["points"]}
    desde = a["observed"][-1]
    en = {p["date"]: p["level_m"] for p in c["own"]["points"]}
    p = next(p for p in a["own"]["points"] if p["date"] in en and p["date"] > HOY.isoformat())
    assert abs((p["level_m"] - desde["level_m"]) - (en[p["date"]] - ser[desde["date"]])) < 0.03


def test_asuncion_con_lectura_mas_nueva_que_clorinda_no_pierde_la_cuenta():
    """Paraguay publica antes que el INA: se copian los cambios de Clorinda desde ese día en adelante."""
    ins = copy.deepcopy(INS)
    s = ins["series"]["h_asuncion"]
    s["points"] = [["2026-12-28", 9.23], ["2026-12-29", 9.29]]
    e = construir(ins, CAL, datetime.fromisoformat("2026-12-29T11:00:00-03:00"))
    a, c = ciudad(e, "asuncion"), ciudad(e, "clorinda")
    en = {p["date"]: p["level_m"] for p in c["own"]["points"]}
    assert len(a["own"]["points"]) >= 28 and a["fall"]
    for p in a["own"]["points"][:7]:
        assert abs((p["level_m"] - 9.29) - (en[p["date"]] - en["2026-12-29"])) < 0.03


def test_ninguna_prueba_depende_de_los_datos_del_dia():
    """Las pruebas corren antes de publicar: si leyeran los datos del día, un dato nuevo frenaría la página."""
    for f in (RAIZ / "tests").glob("test_*.py"):
        t = f.read_text("utf-8")
        assert not re.search(r"data\W+(insumos|estado_parana|noticias)\.json\W+\.?read", t), f.name


def test_nada_llega_despues_del_horizonte_probado():
    for c in estado()["cities"]:
        assert len(c["own"]["points"]) <= REGLAS["horizonte_maximo_dias"] <= max(REGLAS["dias_de_la_cuenta"])


def test_un_tramo_que_sube_no_se_llama_bajada():
    medio = [8 + .05 * d for d in range(11)] + [8.5 - .1 * d for d in range(1, 11)] + [7.5 + .04 * d for d in range(1, 16)]
    f = bajada.fases(8.0, medio, 10, 8.5)
    assert f[2] == "subida" and f[9] == "meseta" and f[18] == "bajada" and f[-1] == "subida"
    for c in estado()["cities"]:
        v = [c["observed"][-1]["level_m"]] + [p["level_m"] for p in c["own"]["points"]]
        for d, p in enumerate(c["own"]["points"], 1):
            assert not (p["phase"] == "bajada" and d >= 8 and v[d] - v[d - 7] >= REGLAS["cambio_de_fase_m"]), (c["id"], p)


def test_a_cada_ciudad_solo_la_lluvia_que_le_llega():
    """El Tebicuary y el Bermejo desembocan aguas abajo de Formosa: no pueden mover Clorinda, Formosa ni Asunción."""
    alcance = {s["id"]: s["reaches"] for r in json.loads((RAIZ / "data/subcuencas.json").read_text("utf-8"))["rios"].values() for s in r}
    for i, mod in MODELO["rivers"].items():
        for cual in mod.values():
            for c in cual["features"]:
                if c[:2] in ("r:", "f:"):
                    for a in W.GRUPOS.get(c.split(":")[1], [c.split(":")[1]]):
                        assert i in alcance[a], (i, a)


def test_la_calibracion_y_reglas_usan_las_mismas_variables():
    for i, mod in REGLAS["modelo"].items():
        for cual, variables in W.opciones(mod):
            assert MODELO["rivers"][i][cual]["features"] == variables
            assert cual in ce.MEDIDA[i] and cual in frase.MEDIDA[i], (i, cual)
            if cual in W.ALTO:
                assert (W.ALTO[cual] in MODELO["rivers"][i]) == ("aprende_rio_alto_m" in mod)


def test_clorinda_y_formosa_miran_el_paraguay_rio_arriba_y_si_falta_siguen_con_la_cuenta_anterior():
    for i in ("clorinda", "formosa"):
        s = Cuenca(copy.deepcopy(INS), INS["series"], HOY).sendas(i)
        assert s["model"] == "principal" and not s["notice"]
        for p, nombre in (("concepcion", "Concepción"), ("rosario", "Rosario (Paraguay)"), ("asuncion", "Asunción")):
            sin = {k: v for k, v in INS["series"].items() if k != "h_" + p}
            x = Cuenca(copy.deepcopy(INS), sin, HOY).sendas(i)
            assert x["model"] == "sin_paraguay" and x["notice"].endswith(f"de {nombre}."), (i, p, x["notice"])
        nada = {k: v for k, v in INS["series"].items() if k[2:] not in ("concepcion", "corrientes")}
        assert Cuenca(copy.deepcopy(INS), nada, HOY).sendas(i)["model"] == "respaldo"
    for i in ("corrientes", "itati", "paso_patria"):
        assert "sin_paraguay" not in MODELO["rivers"][i]


def test_si_no_hay_datos_de_paraguay_la_pagina_lo_dice_y_no_lo_nombra_como_fuente():
    e = estado(lambda i: [i["series"].pop("h_" + p) for p in ("concepcion", "rosario")])
    for i in ("clorinda", "formosa"):
        c = ciudad(e, i)
        assert "Concepción" in c["own"]["notice"] and "Concepción" not in " ".join(c["why"]["learning"]["steps"])
        assert "dmh" not in [k for _, k in c["why"]["learning"]["sources"]]
    assert "Concepción" in " ".join(ciudad(estado(), "clorinda")["why"]["learning"]["steps"])


def test_la_pagina_calcula_lo_mismo_que_el_entrenamiento():
    """Rehace en Python puro, con los datos crudos, un día de 2016 que calibrar_lluvia.py dejó calculado con numpy."""
    leer = lambda n: json.loads((RAIZ / "data" / n).read_text("utf-8"))  # noqa: E731
    al, ll, ca = leer("alturas_historicas.json"), leer("lluvia_historica.json"), leer("caudales_historicos.json")
    areas = {s["id"]: s["area_km2"] for r in leer("subcuencas.json")["rios"].values() for s in r}
    for i, cuentas in MODELO["rivers"].items():
        for cual, mod in cuentas.items():
            e = mod["example"]
            dia = date.fromisoformat(e["date"])
            n, k = (dia - date.fromisoformat(al["from"])).days + 1, (dia - date.fromisoformat(ll["from"])).days + 1
            pasado = {a: ll["rain"][a][k - 130:k] for a in areas}
            h = {p: W.rellenar(v[n - 30:n + 10], REGLAS["hueco_maximo_dias"])[15:30] for p, v in al["levels"].items()}
            c = (dia - date.fromisoformat(ca["from"])).days + 1 - REGLAS["atraso_caudales_dias"]
            h |= {q: [sum(ca["flow"][r][j] for r in v) / 1000 for j in range(c - 15, c)] for q, v in W.CAUDALES.items()}
            lluvias = {g: W.media_areal(pasado, areas, g) for g in W.GRUPOS} | pasado
            x = W.rasgos(mod["features"], h, lluvias, min(e["oni"], MODELO["oni_max"]), MODELO["medians"])
            clima = MODELO["climate_mm_day"]["con" if e["nino"] else "sin"]
            v = W.trayectoria(0, x, mod, lambda g, d: W.futura([], clima[g], dia, d, 1), REGLAS["tope_dato_raro"])
            for d, espera in zip(REGLAS["dias_de_la_cuenta"], e["change_m"]):
                assert abs(v[d] - espera) < 0.005, (i, cual, d)


def test_itati_mira_los_caudales_de_brasil_y_si_faltan_sigue_con_la_cuenta_de_siempre():
    brasil = json.loads((RAIZ / "tests" / "insumos_alto_parana.json").read_text("utf-8"))["series"]
    ser = {**INS["series"], **{k: brasil[k] for k in W.CLAVE.values()}}
    cta = lambda s: Cuenca(copy.deepcopy(INS), s, HOY).sendas("itati")  # noqa: E731
    con, sin = cta(ser), cta(INS["series"])
    assert (con["model"], con["notice"], sin["model"]) == ("con_caudales", None, "principal") and "caudales recientes de Brasil" in sin["notice"]
    a, b = con["paths"]["normal"], sin["paths"]["normal"]
    assert abs(a[7] - b[7]) > .001 and all(abs(a[d] - b[d]) < 1e-9 for d in (1, 2, 16, 30))  # solo cambia donde la prueba dio mejor
    for k in W.CLAVE.values():
        viejo = {**ser, k: {**ser[k], "points": ser[k]["points"][:-6]}}
        assert cta({n: v for n, v in ser.items() if n != k})["model"] == cta(viejo)["model"] == "principal", k
    subir = {**ser, "q_af_porto_primavera": {**ser["q_af_porto_primavera"], "points": [[t, v * (1.5 if t > "2026-12-20" else 1)] for t, v in ser["q_af_porto_primavera"]["points"]]}}
    assert cta(subir)["paths"]["normal"][7] > a[7]  # más agua en camino: más alto
    for i in ("corrientes", "paso_patria", "clorinda", "formosa"):  # con el río alto no mejoraban
        assert "con_caudales" not in MODELO["rivers"][i]
    ins = copy.deepcopy(INS)
    ins["series"] = ser
    c = ciudad(construir(ins, CAL, datetime.fromisoformat("2026-12-29T14:00:00-03:00")), "itati")
    assert "Brasil" in " ".join(c["why"]["learning"]["steps"]) and "ons" in [k for _, k in c["why"]["learning"]["sources"]]


def test_clorinda_con_el_rio_alto_usa_lo_que_aprendio_de_dias_altos():
    c = REGLAS["modelo"]["clorinda"]
    corte = c["evac_m"] - c["aprende_rio_alto_m"]
    assert W.solo_rio_alto(c, corte + .01) and not W.solo_rio_alto(c, corte) and not W.solo_rio_alto(REGLAS["modelo"]["corrientes"], 9)
    e = estado()
    a, b, k = (ciudad(e, i)["fall"]["certainty"]["learned"] for i in ("clorinda", "asuncion", "corrientes"))
    assert a["only_high"] and a == b and not k["only_high"]  # Asunción copia los cambios de Clorinda
    bajar = estado(lambda i: [p.__setitem__(1, p[1] - 6) for p in i["series"]["h_clorinda"]["points"]])
    assert not ciudad(bajar, "clorinda")["fall"]["certainty"]["learned"]["only_high"]
    sin = {k: v for k, v in INS["series"].items() if k != "h_corrientes"}  # si falta un vecino, manda el respaldo
    x = Cuenca(copy.deepcopy(INS), sin, HOY).sendas("clorinda")
    assert x["model"] == "respaldo" and "menos precisa" in x["notice"]


def test_se_explica_como_aprende_la_cuenta():
    for c in estado()["cities"]:
        t = c["why"]["learning"]
        assert (t is None) == (c["id"] == "posadas")
        if t:
            assert "que no había visto" in t["text"] and f"{c['fall']['certainty']['error_cm']['7']} cm" in t["text"] and len(t["sources"]) == (5 if c["id"] in ("clorinda", "formosa", "asuncion") else 4)


# ---------------------------------------------------------------- cuánto acierta
def test_las_tres_tarjetas_siempre_dicen_cuanto_creerles():
    for c in estado()["cities"]:
        for k in ("peak", "minus_1m", "below_evac"):
            if f := c["fall"].get(k):
                assert ("% seguro" in f["sure"]) == (f["pct"] is not None) and re.match(r"\d+ % seguro|chance en 30 días: |sin %: ", f["sure"]), (c["id"], k)


def test_nunca_se_dice_100_y_siempre_de_a_5():
    assert ce.redondo(100) == 95 and ce.redondo(77.4) == 75 and ce.redondo(0) == 5
    for c in estado()["cities"]:
        assert all(p["pct"] is None or 5 <= p["pct"] <= 95 and p["pct"] % 5 == 0 for p in c["own"]["points"])


def test_con_un_rio_nunca_visto_las_fechas_no_llevan_porcentaje():
    x = ce.MEDIDA["clorinda"]["principal"]
    c = ce.Certeza("clorinda", "principal", x["highest_m"] + .2, HOY, False)
    assert c.motivo == "alto" and c.pct("minus_1m", "not_before") is None and c.pct("peak") is None
    ok = ce.Certeza("clorinda", "principal", x["highest_m"] - .5, date(2030, 1, 1), False)
    assert ok.motivo is None and ok.pct("levels", "7")


def test_con_el_rio_muy_bajo_no_se_afirma_nada():
    c = ce.Certeza("corrientes", "principal", 3.0, HOY, False)
    assert c.motivo == "bajo" and c.altura(7) is None and "tan bajo" in c.fecha("minus_1m", {"early": "2027-01-01", "mid": None, "late": None, "chance": None})[1]


def test_el_porcentaje_no_es_mejor_que_lo_que_pasa_en_esta_crecida():
    e = estado()
    for i in REGLAS["modelo"]:
        c = ciudad(e, i)
        h = c["observed"][-1]["level_m"]
        x = ce.MEDIDA[i]["principal"]
        s = x["situations"]["sobre" if h >= x["evac_m"] else "cerca"]["apart"].get("this_flood")
        for k in (3, 7, 14):
            v = s and s["levels"][str(k)]
            if v and v["days"] >= REGLAS["certeza"]["dias_minimos_esta_crecida"]:
                assert c["own"]["points"][k - 1]["pct"] <= ce.redondo(v["pct"]), (i, k)


def test_la_sombra_no_es_mas_angosta_que_el_error_medido():
    c = ciudad(estado(), "corrientes")
    x = ce.MEDIDA["corrientes"]["principal"]["situations"]["sobre"]["margin_cm"]
    for k in (3, 7, 14, 30):
        p = c["own"]["points"][k - 1]
        assert p["level_m"] - p["low_m"] >= -x[str(k)][0] / 100 - .02 and p["high_m"] - p["level_m"] >= x[str(k)][1] / 100 - .02


# ---------------------------------------------------------------- 16 días de pronóstico y 14 de lo que puede pasar
def test_hasta_16_es_pronostico_y_despues_del_30_no_se_dice_nada():
    for c in estado()["cities"]:
        p = c["own"]["points"]
        assert len(p) == 30 and [x["forecast"] for x in p] == [True] * 16 + [False] * 14
        if c["fall"]["stable"]:
            continue
        fin = p[-1]["date"]
        for k in (c["fall"]["minus_1m"], c["fall"]["below_evac"]):
            if k:
                assert all(d is None or d <= fin for d in (k["early"], k["mid"], k["late"])) and (k["when"] == "rango") == bool(k["late"])


def test_lo_que_puede_pasar_no_da_altura_exacta_ni_fecha_unica():
    for c in estado()["cities"]:
        if c["fall"]["stable"] or (c["fall"].get("evidence") or {}).get("number_ok") is False:  # sin cuenta confiable, ese bloque no va
            continue
        b = next(x for x in c["why"]["curve"] if x["title"].startswith("Lo que puede pasar entre"))
        assert "no es un pronóstico" in b["text"] and "llueve" in b["text"] or "llueva" in b["text"]
        assert all(v[-1] in "05" for v in re.findall(r"\d+,\d+(?= m)", b["text"]))  # de medio en medio metro


def test_la_chance_crece_con_los_dias_y_nunca_es_10_de_10():
    for c in estado()["cities"]:
        for k in ("minus_1m", "below_evac"):
            v = [x["of_10"] for x in ((c["fall"].get(k) or {}).get("chances") or [])]
            assert v == sorted(v) and all(0 <= x <= 9 for x in v)


def test_la_chance_que_se_muestra_se_cumplio_en_otros_anios():
    e = estado()
    for i in ("corrientes", "paso_patria", "itati"):
        assert ciudad(e, i)["fall"]["minus_1m"]["chances"]
        for g in ce.MEDIDA[i]["principal"]["chance"]["minus_1m"]["groups"].values():
            assert abs(g["said"] - g["happened"]) <= REGLAS["certeza"]["desvio_maximo_de_la_chance_pct"] and g["seasons"] >= REGLAS["certeza"]["temporadas_minimas"]
    for i in ("formosa", "clorinda", "asuncion"):  # pocas temporadas, un río nunca visto o copia del vecino
        assert not ciudad(e, i)["fall"]["minus_1m"]["chances"]


def test_parte_y_decimos():
    t = list(range(-10, 11))
    assert ce.parte(t, -11) == 0 and ce.parte(t, 10) == 1 and abs(ce.parte(t, 0) - .5) < 1e-9
    assert ce.decimos(.59) == 5 and ce.decimos(1) == 9 and ce.de_cada_10(0) == "menos de 1 de cada 10"


def test_quien_copia_del_vecino_no_afirma_una_certeza():
    c = ciudad(estado(), "asuncion")
    assert all(p["pct"] is None for p in c["own"]["points"]) and "todavía no medimos" in c["fall"]["peak"]["sure"]


def test_la_certeza_dice_cuantos_casos_y_temporadas():
    for i in REGLAS["modelo"]:
        for s in ce.MEDIDA[i]["principal"]["situations"].values():
            assert s["days"] > 0 and s["seasons"] >= REGLAS["certeza"]["temporadas_minimas"], i


def test_el_rango_redondeado_no_queda_mas_angosto_que_el_medido():
    for v in (5.98, 6.24, 7.61, 8.57, 8.74):
        assert bajada.medios(v, -1) <= v + .101 and bajada.medios(v, 1) >= v - .101
    assert bajada.medios(5.98, -1) == 6 and bajada.medios(8.64, 1) == 9


def test_no_dice_que_nunca_se_midio_un_rio_tan_alto():
    """Formosa llegó a 10,73 m en 1983: la falta es de años probados, no de crecidas."""
    import certeza
    assert "nunca se midió" not in certeza.SIN["alto"] and "años que probamos" in certeza.SIN["alto"]


# ---------------------------------------------------------------- la frase de cada ciudad
def test_cada_ciudad_tiene_una_frase_con_su_acierto():
    for c in estado()["cities"]:
        f = c["fall"]["phrase"]
        assert "%" not in f["text"] and ("de cada 10" in f["sure"]) == (f["of_10"] is not None)
        assert f["of_10"] is None or f["of_10"] >= 8 or "poco segura" in f["sure"]


def test_si_ninguna_frase_llega_va_la_que_mas_se_cumplio():
    hoy = date(2026, 12, 28)
    p = [{"date": "2027-01-04", "low_m": 11.08, "high_m": 11.67, "pct": 10}] * 7
    x = {"max_days": 30, "pct": 77, "seasons": 4, "tested_14_days_or_more": None}
    f = frase.elegir(hoy, 10.4, 8.3, p, {"early": None}, x)
    assert f["kind"] == "sigue_sobre_la_marca" and f["of_10"] == 7 and f["sure"].startswith("Es poco segura: se cumplió 7 de cada 10") and "solo 4 temporadas" in f["sure"]
    assert frase.elegir(hoy, 10.4, 8.3, [{**p[0], "pct": 80}] * 7, {"early": None}, x)["kind"] == "altura_a_7_dias"


def test_la_frase_no_contradice_la_tarjeta():
    for c in estado()["cities"]:
        f, k = c["fall"]["phrase"], c["fall"].get("below_evac")
        if f["kind"] == "sigue_sobre_la_marca":
            assert c["observed"][-1]["level_m"] >= REGLAS["modelo"][c["id"]]["evac_m"]
            assert not k["early"] or f["until"] < k["early"]


def test_frase_segura_poco_segura_y_sin_medir():
    hoy, p = date(2026, 12, 28), [{"date": "2027-01-04", "low_m": 7.84, "high_m": 8.91, "pct": 45}] * 7
    x = {"pct": 91, "max_days": 17, "seasons": 8, "tested_14_days_or_more": {"pct": 83, "seasons": 5}}
    f = frase.elegir(hoy, 8.2, 7, p, {"early": "2027-01-12"}, x)
    assert f["text"].endswith("hasta el 11 de enero.") and f["of_10"] == 8  # a 14 días o más vale el acierto de esos plazos
    assert frase.elegir(hoy, 8.2, 7, p, {"early": None}, x)["until"] == "2027-01-14"  # no pasa de lo probado
    f = frase.elegir(hoy, 8.2, 7, p, {"early": "2027-01-02"}, x)
    assert f["text"] == "El 4 de enero estaría entre 7,8 y 9,0 m." and "poco segura: acertó 4 de cada 10" in f["sure"]
    assert frase.elegir(hoy, 6.5, 7, p, None, x)["kind"] == "altura_a_7_dias"
    assert "solo 4 temporadas" in frase.elegir(hoy, 8.2, 7, p, {"early": None}, {**x, "seasons": 4})["sure"]
    assert "No pudimos medir" in frase.elegir(hoy, 8.2, None, [{**p[0], "pct": None}] * 7, None, None)["sure"]


def test_el_margen_de_esta_crecida_crece_por_lo_menos_en_proporcion():
    for i in ("corrientes", "paso_patria", "itati", "clorinda", "formosa"):
        t = {int(k): v for k, v in ce.MEDIDA[i]["principal"]["this_flood"]["margin_cm"].items()}
        ks = [k for k in sorted(t) if k <= REGLAS["certeza"]["esta_crecida_hasta_dia"]]
        for a, b in zip(ks, ks[1:]):
            assert all(abs(t[b][j]) >= abs(t[a][j]) * b / a - b / a - 1 for j in (0, 1)), (i, a, b)  # se perdona el redondeo a cm


def test_los_cm_por_dia_salen_de_la_curva():
    MES = {"diciembre": 12, "enero": 1}
    for c in estado()["cities"]:
        pts = {p["date"]: p["level_m"] for p in c["own"]["points"]} | {o["date"]: o["level_m"] for o in c["observed"]}
        for d1, m1, d2, m2, cm in re.findall(r"Entre el (\d+) (?:de (\w+) )?y el (\d+) de (\w+) bajaría unos (\d+) cm por día", c["why"]["curve"][0]["text"]):
            anio = lambda x: 2026 if MES[x] == 12 else 2027  # noqa: E731
            a, z = date(anio(m1 or m2), MES[m1 or m2], int(d1)) - timedelta(days=1), date(anio(m2), MES[m2], int(d2))
            if a.isoformat() in pts:
                assert abs(100 * (pts[a.isoformat()] - pts[z.isoformat()]) / (z - a).days - int(cm)) <= .6, (c["id"], d1, d2)
