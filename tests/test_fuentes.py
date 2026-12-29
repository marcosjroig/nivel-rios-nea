import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import fetch_and_balance as fb  # noqa: E402
import fuentes as fu  # noqa: E402
from estado import construir  # noqa: E402

AHORA = datetime.fromisoformat("2026-12-29T07:00:00-03:00")
OBS = [{"timestart": "2026-12-28T03:00:00.000Z", "valor": 8.27}, {"timestart": "2026-12-27T03:00:00.000Z", "valor": 8.23},
       {"timestart": "2026-12-26T03:00:00.000Z", "valor": 999}, {"timestart": "2026-12-25T03:00:00.000Z", "valor": None}]


def cargar():
    return json.loads((RAIZ / "tests/insumos_prueba.json").read_text("utf-8")), json.loads((RAIZ / "data/calibracion.json").read_text("utf-8"))


def test_ina_ordena_pasa_a_hora_argentina_y_descarta_absurdos():
    esperado = [["2026-12-27T00:00-03:00", 8.23], ["2026-12-28T00:00-03:00", 8.27]]
    assert fu.parse_observaciones(OBS, -2, 12) == esperado
    assert fu.parse_observaciones({"observaciones": OBS}, -2, 12) == esperado
    with pytest.raises(ValueError):
        fu.parse_observaciones([], -2, 12)


def test_ina_rechaza_una_serie_de_otra_estacion():
    js = {"estacion": {"nombre": "Itatí", "nivel_alerta": 6.8, "nivel_evacuacion": 7.5, "cero_ign": None}, "observaciones": OBS}
    assert fu.parse_estacion(js, "ITATI", -2, 13)["evac_m"] == 7.5
    with pytest.raises(ValueError):
        fu.parse_estacion(js, "Goya", -2, 13)


def test_pronostico_ina():
    t = "2027-01-05T03:00:00Z"
    js = {"features": [{"properties": {"estacion_nombre": "Corrientes", "var_abrev": "altura", "fecha_emision": "2026-12-29T03:00:00Z",
                                       "timeseries": json.dumps([[t, 7.6, "inferior"], [t, 7.82, "medio"], [t, 8.4, "superior"]])}}]}
    assert fu.parse_pronostico(js)["points"] == [{"date": "2027-01-05", "low_m": 7.6, "level_m": 7.82, "high_m": 8.4}]


def test_ons():
    txt = ("id;nom_reservatorio;din_instante;val_vazaoafluente;val_vazaoturbinada;val_vazaovertida;val_vazaodefluente\n"
           "1;ITAIPU;2026-12-27;27500;10559;18080;28639\n2;FURNAS;2026-12-27;1;1;1;1\n")
    r = fu.parse_ons(txt)
    assert r["q_itaipu_out"] == [["2026-12-27", 28639]] and r["q_itaipu_spill"][0][1] == 18080


def test_lluvia_promedia_puntos_y_separa_pasado_de_futuro():
    d = {"time": list(range(18)), "precipitation_sum": [0] * 9 + [10] * 5 + [99, 1, 2, 3], "precipitation_probability_max": [0] * 14 + [60, 0, 0, 0]}
    otro = {**d, "precipitation_sum": [0] * 9 + [20] * 5 + [99, 1, 2, 3]}
    r = fu.parse_lluvia([{"daily": d}, {"daily": otro}])
    assert (r["last5_mm"], r["prob_today"], r["next3_mm"], len(r["daily_mm"])) == (75, 60, 6, 14)


def test_si_fallan_todas_las_fuentes_queda_el_ultimo_dato(monkeypatch):
    ins, cal = cargar()
    monkeypatch.setattr(fu, "bajar", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("sin red")))
    reg = fb.actualizar(ins, cal, AHORA)
    assert not any(r["ok"] for r in reg)
    e = construir(ins, cal, AHORA, "respaldo", reg)
    fb.validar(e)
    c = e["nodes"][-1]
    assert c["main"]["level_m"] is not None and "falló la fuente" in c["provenance"][0]["notes"]


def test_dato_viejo_se_marca_y_no_se_esconde():
    ins, cal = cargar()
    e = construir(ins, cal, datetime.fromisoformat("2027-01-10T07:00:00-03:00"))
    assert all(n["stale"] for n in e["nodes"] if n["type"] == "gauge")
    assert e["headline"]["level_m"] is not None


def test_sin_ninguna_serie_no_se_rompe():
    _, cal = cargar()
    fuente = {"unit": "m3/s", "source": "ons", "captured_at": "2026-12-28", "points": [["2026-12-28", 1e4]]}
    e = construir({"series": {"q_itaipu_out": fuente, "q_yacyreta_out": fuente}}, cal, AHORA)
    fb.validar(e)
    assert e["nodes"][-1]["status"] == "sin_dato"


def test_todo_numero_tiene_fuente_hora_y_confianza():
    ins, cal = cargar()
    e = construir(ins, cal, AHORA)
    fb.validar(e)
    for n in e["nodes"]:
        for f in n["technical"]:
            if f["value"] is not None:
                assert f["kind"] and f["at"] and f["confidence"] != "sin_dato", (n["id"], f["key"])


def test_orden_aguas_abajo_y_escalas_separadas():
    ins, cal = cargar()
    ids = [n["id"] for n in construir(ins, cal, AHORA)["nodes"]]
    assert ids.index("itaipu") < ids.index("iguazu") < ids.index("posadas") < ids.index("yacyreta") < ids.index("itati") < ids.index("paso_patria")
    assert {"clorinda", "formosa"} <= set(ids)


def test_huella_ignora_horas_de_captura():
    ins, cal = cargar()
    a, b = construir(ins, cal, AHORA), construir(ins, cal, AHORA.replace(hour=8))
    assert fb.huella(a) == fb.huella(b)
    ins["series"]["h_corrientes"]["points"][-1][1] = 8.30
    assert fb.huella(construir(ins, cal, AHORA)) != fb.huella(a)


def test_unir_no_duplica_la_lectura_de_medianoche():
    r = fb.unir({"points": [["2026-12-27", 8.2], ["2026-12-28", 8.27]]}, {"points": [["2026-12-28T00:00-03:00", 8.28]]})
    assert r["points"] == [["2026-12-27", 8.2], ["2026-12-28", 8.28]]


def test_corrida_completa_con_red_simulada(monkeypatch):
    """Pasa por todos los conectores con respuestas en el formato de cada fuente."""
    ins, cal = cargar()

    def bajar(url, **k):
        if "series_id=" in url:
            v = 20000 if any(f"series_id={i}&" in url for i in (26685, 26684, 26605, 26652)) else 8.0
            r = [{"timestart": "2026-12-29T03:00:00.000Z", "valor": v}]
        elif "/obs/puntual/series?" in url:
            r = {"features": [{"properties": {"nombre": "Puerto Iguazú", "id": 9, "proc_id": 1}}]}
        elif "/obs/puntual/series/" in url:
            n = {"17": "Itatí", "18": "Paso de la Patria", "9": "Puerto Iguazú"}[url.split("/series/")[1].split("?")[0]]
            r = {"estacion": {"nombre": n, "nivel_alerta": 6.5, "nivel_evacuacion": 7.0, "cero_ign": 40.0},
                 "observaciones": [{"timestart": "2026-12-29T03:00:00.000Z", "valor": 9.0}]}
        else:
            raise RuntimeError("fuera de esta prueba")
        return json.dumps(r).encode()

    monkeypatch.setattr(fu, "bajar", bajar)
    reg = fb.actualizar(ins, cal, AHORA)
    assert all(r["ok"] for r in reg if r["name"].startswith("INA ") and r["name"] not in ("INA pronóstico", "INA reporte")), reg
    e = construir(ins, cal, AHORA, "parcial", reg)
    fb.validar(e)
    assert e["headline"]["level_m"] == 8.0 and ins["meta"]["itati"]["evac_m"] == 7.0
