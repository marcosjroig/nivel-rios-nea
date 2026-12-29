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
            n = {"17": "Itatí", "18": "Paso de la Patria", "9": "Puerto Iguazú", "19": "Corrientes", "57": "Puerto Formosa", "55": "Puerto Pilcomayo", "14": "Posadas", "16": "Itá Ibaté"}[url.split("/series/")[1].split("?")[0]]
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
    assert e["headline"]["level_m"] == 9.0 and ins["meta"]["itati"]["evac_m"] == 7.0  # 9 es la escala; 8, la media diaria


def test_si_la_escala_no_responde_queda_la_media_diaria(monkeypatch):
    def falla(k):
        raise RuntimeError("sin respuesta")
    monkeypatch.setattr(fu, "ina_estacion", falla)
    monkeypatch.setattr(fu, "ina_diaria", lambda k: {"points": [["2026-12-28", 8.27]]})
    assert fu.ina_altura("h_corrientes")["points"][-1][1] == 8.27
    with pytest.raises(RuntimeError):
        fu.ina_altura("h_itati")  # no tiene media diaria


# ---------------------------------------------------------------- Yacyretá (EBY), ANA de Brasil y dos fuentes del mismo dato
MUESTRA = {n: (RAIZ / "tests/muestras" / n).read_text("utf-8") for n in ("eby_lista.html", "eby_resumen.html", "ana_cataratas.xml")}


def test_yacyreta_se_lee_de_su_propio_sitio():
    dias = fu.parse_eby_lista(MUESTRA["eby_lista.html"])
    assert max(dias) == "2026-12-29" and len(dias) == 9 and not any("alerta" in u for u in dias.values())
    assert fu.parse_eby(MUESTRA["eby_resumen.html"], "2026-12-29") == {"q_yacyreta_in": 33400, "q_yacyreta_spill": 19500, "h_lago_yacyreta": 82.86}
    with pytest.raises(ValueError):  # el resumen de otro día no se toma por el de hoy
        fu.parse_eby(MUESTRA["eby_resumen.html"], "2026-12-28")
    with pytest.raises(ValueError):
        fu.parse_eby_lista("<html>error</html>")
    loco = MUESTRA["eby_resumen.html"].replace("82.86", "8.286").replace("33.400", "3")
    assert set(fu.parse_eby(loco, "2026-12-29")) <= {"q_yacyreta_spill", "h_lago_yacyreta"}


def test_ana_promedia_dias_completos_y_descarta_hoy():
    x = MUESTRA["ana_cataratas.xml"]
    assert fu.parse_ana(x, 65992500, 50000, "2026-12-29") == [["2026-12-28", 1888]]  # el 27 está cortado y el 29 no terminó
    for codigo, maximo in ((67100000, 50000), (65992500, 100)):
        with pytest.raises(ValueError):
            fu.parse_ana(x, codigo, maximo, "2026-12-29")


def _dos(ultimo_ina, otra=1.0):
    serie = lambda s, dias, k: {"unit": "m3/s", "source": s, "url": s, "captured_at": "2026-12-29", "points": [[f"2026-12-{d}", 30000 * k] for d in dias]}  # noqa: E731
    return {"series": {"q_yacyreta_in": serie("ina_a5", range(15, ultimo_ina + 1), 1)}, "respaldos": {"q_yacyreta_in": serie("eby", range(15, 30), otra)}}


@pytest.mark.parametrize("ultimo_ina,otra,queda", [(28, 1.02, "ina_a5"), (24, 1.02, "eby"), (24, 1.3, "ina_a5"), (17, 1.02, "ina_a5")],
                         ids=["la de siempre está al día", "vieja y coincidían", "vieja pero no coincidían", "pocos días para comparar"])
def test_cual_se_usa_cuando_hay_dos_fuentes(ultimo_ina, otra, queda):
    ins = _dos(ultimo_ina, otra)
    r = fb.elegir(ins, "q_yacyreta_in", AHORA)
    assert r["used"] == queda == ins["series"]["q_yacyreta_in"]["source"] and r["days"] == ultimo_ina - 14
    assert len({tuple(p) for p in ins["series"]["q_yacyreta_in"]["points"]}) == (15 if queda == "eby" else ultimo_ina - 14)  # nunca se mezclan


def test_el_respaldo_sigue_mientras_la_de_siempre_no_vuelve():
    ins = _dos(24)
    fb.elegir(ins, "q_yacyreta_in", AHORA)
    ins["respaldos"]["q_yacyreta_in"]["points"].append(["2026-12-30", 31000])
    assert fb.elegir(ins, "q_yacyreta_in", AHORA)["used"] == "eby" and ins["series"]["q_yacyreta_in"]["points"][-1][1] == 31000


CAB = "id_postofluv;nom_postofluviometrico;val_latitude;val_longitude;nom_rio;nom_bacia;din_medicao;val_vazaomedia;val_vazaomediaincr"


def test_rios_entre_porto_primavera_e_itaipu():
    """Formato y números reales del 27/12/2026. El archivo viene desordenado."""
    f = [CAB, "64693000;NOVO PORTO TAQUARA;-23.1981;-53.3042;RIO IVAI  ;BACIA DO RIO PARANA ;2026-12-27;1714.26;0.0", "64693000;X;0;0;R;B;2026-12-26;1700;0", "64831000;X;0;0;R;B;2026-12-27;1137.4;0", "64831000;X;0;0;R;B;2026-12-25;;0", "1;X;0;0;R;B;2026-12-27;9;0"]
    r = fu.parse_postos("\n".join(f))
    assert r == {"q_ivai": [["2026-12-26", 1700], ["2026-12-27", 1714]], "q_piquiri": [["2026-12-27", 1137]], "q_af_ivai_piquiri": [["2026-12-27", 2851]]}
    with pytest.raises(ValueError):
        fu.parse_postos(CAB)


def test_el_cambio_de_anio_no_corta_los_datos_de_brasil(monkeypatch):
    from datetime import date
    viejo, nuevo = f"{CAB}\n64693000;X;0;0;R;B;2026-12-31;100;0\n", f"{CAB}\n64693000;X;0;0;R;B;2027-01-01;110;0\n"
    for hay, quedan in (({"2026": viejo}, 1), ({"2026": viejo, "2027": nuevo}, 2), ({"2027": nuevo}, 1)):
        def bajar(url, hay=hay, **k):
            y = url[-8:-4]
            if y not in hay:
                raise RuntimeError("404")
            return hay[y].encode()
        monkeypatch.setattr(fu, "bajar", bajar)
        monkeypatch.setattr(fu, "_ons", {})
        assert len(fu.parse_postos(fu._ons_anual(fu.POSTOS, date(2027, 1, 1))[1])["q_ivai"]) == quedan
    with pytest.raises(RuntimeError):
        monkeypatch.setattr(fu, "bajar", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("sin red")))
        monkeypatch.setattr(fu, "_ons", {})
        fu._ons_anual(fu.POSTOS, date(2027, 1, 1))
