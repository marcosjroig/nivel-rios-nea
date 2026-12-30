"""Fechas con rango, un solo criterio de bajada, causas que llegan a la ciudad y textos que no se contradicen."""
import copy
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
from estado import construir  # noqa: E402

CAL = json.loads((RAIZ / "data/calibracion.json").read_text("utf-8"))
SUB = [s["id"] for r in json.loads((RAIZ / "data/subcuencas.json").read_text("utf-8"))["rios"].values() for s in r]
INS = json.loads((RAIZ / "tests/insumos_prueba.json").read_text("utf-8"))
HOY = date(2026, 12, 28)
CIUDADES = ["corrientes", "paso_patria", "itati", "posadas", "formosa", "clorinda", "asuncion"]
FECHA = r"\d+ de (?:enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre)"


def estado(lluvia=5.0, rios=None):
    """rios: {serie: función(j)} con el valor de cada día j (0 es hoy)."""
    ins = copy.deepcopy(INS)
    if rios:
        ins["outlook_ina"] = None
    for k, f in (rios or {}).items():
        p = ins["series"][k]["points"]
        ins["series"][k]["points"] = [[t, f(j - len(p) + 1)] for j, (t, _) in enumerate(p)]
    dias = lluvia if callable(lluvia) else lambda k: lluvia
    ins["lluvia_afluentes"] = {"medida": {}, "medida_at": None, "prevista_at": None,
                               "prevista": {i: {(HOY + timedelta(days=k)).isoformat(): dias(k) for k in range(1, 17)} for i in SUB}}
    return construir(ins, CAL, datetime.fromisoformat("2026-12-29T07:00:00-03:00"))


def ciudad(e, i):
    return next(c for c in e["cities"] if c["id"] == i)


def facil(e, i):
    return " ".join(x["text"] for x in next(n for n in e["nodes"] if n["id"] == i)["easy"])


def resumen(e, i):
    return ciudad(e, i)["why"]["curve"][0]["text"]


REAL = estado()


def quieto_bajo(h, dq=0, dh=0.0):
    return {"q_yacyreta_out": lambda j: 18000 + dq * j, "q_itaipu_out": lambda j: 18000 + dq * j,
            **{"h_" + k: lambda j: h + dh * j for k in ("corrientes", "clorinda", "formosa", "itati", "paso_patria", "itaibate", "iguazu")}}


@pytest.mark.parametrize("i", CIUDADES)
def test_ninguna_fecha_estimada_va_sola(i):
    """Toda frase con una fecha futura trae la otra punta del rango, o dice hasta dónde puede estirarse."""
    for e in (REAL, estado(25.0), estado(0.0)):
        c = ciudad(e, i)
        texto = facil(e, i) + " " + " ".join(x["text"] for x in c["why"]["curve"] if x["title"] == "En resumen")
        assert not re.search(r"\bvan? a (?!la )", texto), texto
        assert "Lo más probable" not in texto
        for f in re.split(r"(?<=[.!])\s", texto):
            if re.search(FECHA, f) and "desde el 1 de octubre" not in f:
                assert re.search(r"[Ee]ntre el .* y el |como pronto|de cada 10|más de la mitad de los caminos", f), f


def test_el_punto_mas_alto_de_clorinda_y_asuncion_tiene_rango():
    for i in ("clorinda", "asuncion"):
        c = ciudad(REAL, i)
        p = c["fall"]["peak"]
        ciego = (c["fall"].get("evidence") or {}).get("number_ok") is False
        assert p["from"] < p["to"] and ("No sabemos qué día" if ciego else "cerca de su punto más alto entre el") in facil(REAL, i)


@pytest.mark.parametrize("i", CIUDADES)
def test_tarjeta_curva_y_textos_empiezan_a_bajar_el_mismo_dia(i):
    for e in (REAL, estado(25.0), estado(0.0)):
        c = ciudad(e, i)
        if c["fall"]["stable"]:
            continue
        pk, pts = c["fall"]["peak"], c["own"]["points"]
        baja = next((p["date"] for p in pts if p["phase"] == "bajada"), None)
        if not baja:  # con mucha lluvia puede no bajar en 30 días
            assert pk["falls"] is None
            continue
        assert pk["to"] < baja and pk["falls"][0] == baja <= pk["falls"][1]
        assert all(p["phase"] == "meseta" for p in pts if pk["from"] <= p["date"] <= pk["to"])
        d = date.fromisoformat(baja).day
        if baja <= pts[11]["date"] and not (c["fall"].get("evidence") or {}).get("number_ok") is False:  # el ritmo se dice solo dentro del pronóstico de 16 días
            assert re.search(rf"Entre el {d} (?:de \w+ )?y el {FECHA} (?:bajaría|quedaría)", resumen(e, i)), resumen(e, i)


def test_si_el_ina_espera_la_bajada_mas_tarde_se_dan_las_dos_fechas():
    c = ciudad(REAL, "corrientes")
    a, b = c["fall"]["peak"]["falls"]
    assert b == "2027-01-04" > a
    assert re.search(rf"entre el {FECHA}, según nuestra cuenta, y el 4 de enero, según lo que espera el INA en Corrientes", facil(REAL, "itati"))


def test_el_record_se_da_con_la_banda_y_no_con_un_dia():
    c = ciudad(REAL, "formosa")
    a, b = c["record"]["own_estimate_range"]
    pasa = [p["date"] for p in c["own"]["points"] if p["high_m"] >= c["record"]["level_m"]]
    assert a == pasa[0] <= c["record"]["own_estimate_date"] and (b is None or b >= c["record"]["own_estimate_date"])


@pytest.mark.parametrize("i", CIUDADES)
def test_la_causa_es_un_rio_que_llega_a_la_ciudad(i):
    crecen = estado(5.0, {"h_clorinda": lambda j: 9.5 + .1 * j, "q_yacyreta_out": lambda j: 36000 + 400 * j})
    for e in (REAL, crecen):
        c = ciudad(e, i)
        llega = {u["node"] for u in c["upstream"]}
        s = resumen(e, i)
        if "clorinda" not in llega and i != "clorinda" and i != "asuncion":
            assert "Paraguay sigue" not in s, s
        if "yacyreta" not in llega and i != "posadas":
            assert "Yacyretá" not in s, s
        assert "sus afluentes juntaron" not in s  # el Tebicuary cuenta en esa lluvia y desemboca más abajo
    assert "el Paraguay sigue creciendo" in resumen(crecen, "corrientes")


def test_el_cuadro_de_el_nino_no_contradice_la_fecha():
    for t in REAL["basin"]["why_compare"].values():
        assert "lo prudente es esperar" not in t
        assert "no es otra fecha para bajar de la marca" in t and "por primera vez" in t


# ---- ríos inventados
def test_quieto_solo_si_casi_no_cambio_en_una_semana():
    assert "quieto" in resumen(estado(4.0, quieto_bajo(3.5)), "corrientes")
    s = resumen(estado(0.0, quieto_bajo(5.5, dq=-300, dh=.05)), "corrientes")
    assert "quieto" not in s and "subió 35 cm en 7 días" in s and "marca de evacuación" in s, s


def test_no_dice_que_seguiria_bajando_si_no_esta_bajando():
    vistos = set()
    for lluvia in (0.0, 4.0, 15.0):
        for h in (3.5, 5.5, 7.5):
            for dh in (-.05, 0.0, .03):
                for dq in (-300, 300):
                    e = estado(lluvia, quieto_bajo(h, dq, dh))
                    for i in ("corrientes", "clorinda", "formosa"):
                        s = resumen(e, i)
                        assert "Seguiría bajando" not in s or "ya está bajando" in s, s
                        vistos |= {x for x in ("puede crecer", "quieto", "ya está bajando") if x in s}
    assert len(vistos) == 3


def test_si_ya_sube_no_dice_que_volveria_a_subir():
    e = estado(25.0)
    for i in ("clorinda", "formosa"):
        t = ciudad(e, i)["why"]["tributaries"]
        assert "volver a subir" not in t and "podría seguir subiendo" in t, t
    baja = estado(25.0, {"h_clorinda": lambda j: 7 - .1 * j, "h_formosa": lambda j: 8 - .1 * j, "h_corrientes": lambda j: 6 - .1 * j,
                         "q_yacyreta_out": lambda j: 12000 - 800 * j, "q_itaipu_out": lambda j: 12000 - 800 * j})
    assert any("podría volver a subir" in ciudad(baja, i)["why"]["tributaries"] for i in ("clorinda", "corrientes"))


def test_la_lluvia_prevista_se_compara_en_5_dias():
    """La marca se midió en 5 días seguidos: se compara con los 5 días previstos más lluviosos, no con 7."""
    e = estado(lambda k: 30 if k in (1, 7) else 5)
    assert all(t["next7"]["mm"] == 85 and t["next7"]["max5_mm"] == 50 for t in e["basin"]["tributaries"])
    for i in ("corrientes", "clorinda", "formosa"):
        assert "50 mm en 5 días" in ciudad(e, i)["why"]["tributaries"]


@pytest.mark.parametrize("i", CIUDADES)
def test_la_lluvia_que_ya_llego_no_se_niega(i):
    c = ciudad(REAL, i)
    a = int(re.search(r"tarda (\d+) a", c["why"]["rain"])[1])
    assert ("todavía no se ve en el río" in c["why"]["rain"]) == (a >= 5), c["why"]["rain"]
