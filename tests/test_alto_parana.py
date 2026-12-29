"""El Alto Paraná con los datos reales de diciembre de 2026 guardados, y con datos rotos a propósito."""
import copy
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import alto_parana as ap  # noqa: E402
import contraprueba as cp  # noqa: E402

HOY = date(2026, 12, 28)
DATOS = json.loads((RAIZ / "tests" / "insumos_alto_parana.json").read_text("utf-8"))["series"]


@pytest.fixture()
def S():
    return copy.deepcopy(DATOS)


def poner(S, serie, dia, v):
    S[serie]["points"] = [p for p in S[serie]["points"] if p[0][:10] != dia.isoformat()] + ([[dia.isoformat(), v]] if v is not None else [])


def real(serie, dia):
    return next(v for t, v in DATOS[serie]["points"] if t[:10] == dia.isoformat())


def test_la_suma_cierra_con_lo_que_entra_a_itaipu(S):
    b = ap.bloque(S)
    assert b["date"] == HOY.isoformat() and b["inflow"] == {"m3s": 25400, "margin_m3s": b["inflow"]["margin_m3s"], "measured": True}
    assert b["closes"] and b["doubtful"] == [] and abs(b["sum"]["m3s"] - b["inflow"]["m3s"]) <= 1.5 * b["sum"]["margin_m3s"]
    assert abs(sum(p["m3s"] for p in b["parts"]) - b["sum"]["m3s"]) <= 300
    assert [p["m3s"] for p in b["parts"]] == sorted((p["m3s"] for p in b["parts"]), reverse=True)
    assert [p["id"] for p in b["parts"] if not p["measured"]] == ["sin_medir"]


def test_itaipu_afloja_porque_afloja_porto_primavera(S):
    b = ap.bloque(S)
    assert b["parts"][0]["id"] == "porto_primavera" and b["coming"]["change_m3s"] < 0 < b["coming"]["margin_m3s"]
    assert "soltaría" in b["text"] and "más o menos" in b["text"] and "va a" not in b["text"]


@pytest.mark.parametrize("quien,serie", [("itaipu", "q_itaipu_out"), ("itaipu_in", "q_itaipu_in"), ("porto_primavera", "q_af_porto_primavera"), ("paranapanema", "q_af_paranapanema"), ("ivai", "q_ivai"), ("piquiri", "q_piquiri")])
@pytest.mark.parametrize("roto,motivo", [(None, "falta"), (3, "absurdo"), (99999, "absurdo")])
def test_lo_que_falta_o_es_imposible_se_deduce(S, quien, serie, roto, motivo):
    dia = HOY
    poner(S, serie, dia, roto)
    b = ap.bloque(S)
    d = [x for x in b["doubtful"] if x["id"] == quien]
    assert len(d) == 1 and d[0]["reason"] == motivo and "deducido, no medido" in d[0]["text"]
    assert abs(d[0]["deduced_m3s"] - real(serie, dia)) <= 2 * d[0]["margin_m3s"]


@pytest.mark.parametrize("quien,serie,veces", [("itaipu", "q_itaipu_out", .6), ("itaipu", "q_itaipu_out", 1.4), ("porto_primavera", "q_af_porto_primavera", .6), ("porto_primavera", "q_af_porto_primavera", 1.6)])
def test_un_numero_creible_que_no_cierra(S, quien, serie, veces):
    dia = HOY - timedelta(days=2)
    poner(S, serie, dia, real(serie, dia) * veces)
    assert [(x["id"], x["reason"]) for x in ap.bloque(S)["doubtful"]] == [(quien, "no_cierra")]


def test_si_itaipu_no_publica_hace_dias_la_entrada_es_deducida(S):
    for k in ("q_itaipu_out", "q_itaipu_in"):
        for n in range(3):
            poner(S, k, HOY - timedelta(days=n), None)
    b = ap.bloque(S)
    assert not b["inflow"]["measured"] and "deducido, no medido" in b["text"]
    assert abs(b["inflow"]["m3s"] - real("q_itaipu_in", HOY)) <= 2 * b["inflow"]["margin_m3s"]


def test_sin_los_rios_nuevos_no_hay_bloque_y_la_pagina_sigue(S):
    for k in ("q_af_porto_primavera", "q_ivai"):
        assert ap.bloque({n: v for n, v in S.items() if n != k}) is None
    assert ap.seguro({}) is None and ap.seguro({"q_ivai": 3}) is None


def test_los_pesos_del_viaje_suman_uno():
    c = json.loads(ap.ARCHIVO.read_text("utf-8"))
    for nivel in ("low", "high"):
        assert all(abs(sum(v.values()) - 1) < .01 for v in c["travel"][nivel].values())


def test_queda_en_el_estado():
    import jsonschema
    from estado import construir
    from motor import ART
    leer = lambda p: json.loads((RAIZ / p).read_text("utf-8"))  # noqa: E731
    ins = leer("tests/insumos_cuenta.json")
    for con in (False, True):
        if con:
            ins["series"].update({k: v for k, v in DATOS.items() if k.startswith("q_") and k not in ins["series"]})
        e = construir(ins, leer("data/calibracion.json"), datetime(2026, 12, 29, 14, tzinfo=ART))
        jsonschema.validate(e, leer("schema/estado_parana.schema.json"))
        assert (e["basin"]["upper_parana"] is not None) == con
    assert cp.NOMBRE["itaipu"] == ap.NOMBRE["itaipu"]
