"""La lluvia prevista: lectores de cada servicio, la chance y la foto diaria. Con muestras guardadas, sin red."""
import io
import json
import sys
import urllib.error
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import fuentes as fu  # noqa: E402
import porque  # noqa: E402
import servicios_lluvia as S  # noqa: E402
from cuenca import Cuenca  # noqa: E402
from estado import construir  # noqa: E402
from fetch_and_balance import validar  # noqa: E402

AHORA = datetime.fromisoformat("2026-12-29T18:00:00-03:00")
MUESTRA = RAIZ / "tests" / "lluvia"
MAPA = (MUESTRA / "noaa_024.grb2").read_bytes()
CALIB = json.loads((RAIZ / "data/calibracion.json").read_text("utf-8"))
CAL = json.loads((RAIZ / "data/calibracion.json").read_text("utf-8"))["rain"]["regions"]
CUENTA = json.loads((RAIZ / "tests/insumos_cuenta.json").read_text("utf-8"))
INS = json.loads((RAIZ / "tests/insumos_prueba.json").read_text("utf-8"))


def test_mapa_de_la_noaa_da_lo_mismo_que_la_libreria_oficial():
    m = S.leer_grib2(MAPA)  # los valores de control salieron de eccodes, del ECMWF
    assert set(m) == {(18, 24), (0, 24)}
    f = m[0, 24]
    assert (f(-27.5, -59), f(-14, -46), f(-29, -68)) == (3.375, 0.0, 2.75)
    assert m[18, 24](-27.5, -59) == 1.25
    with pytest.raises(ValueError):
        f(10, -59)
    for roto in (b"<html>no existe</html>", MAPA[:900], MAPA[:-1]):
        with pytest.raises(ValueError):
            S.leer_grib2(roto)


def test_noaa_resta_medianoches_y_si_falta_la_ultima_corrida_usa_la_anterior(monkeypatch):
    pedidos = []

    def bajar(u, *_):
        pedidos.append(u)
        if "gfs.t18z" in u:
            raise RuntimeError("404")
        return int(u.split(".f")[1][:3]).to_bytes(2, "big")
    monkeypatch.setattr(S, "leer_grib2", lambda b: {(0, int.from_bytes(b, "big")): lambda la, lo: float(int.from_bytes(b, "big"))})
    r = S.noaa({"x": [[-27, -58]]}, AHORA, bajar)["x"]
    assert list(r) == ["2026-12-30", "2026-12-31"] + [f"2027-01-0{k}" for k in range(1, 6)] and set(r.values()) == {24.0}
    assert "gfs.t12z" in pedidos[-1] and pedidos[-1].split(".f")[1][:3] == "015"  # las 12 UTC + 15 h = medianoche en Argentina


def test_noruega_suma_por_dia_de_argentina():
    js = json.loads((MUESTRA / "noruega.json").read_text("utf-8"))
    v = S.parse_noruega(js, AHORA)
    assert [round(x, 1) for x in v] == [72.8, 0.0, 0.0, 0.0, 5.2, 7.6, 1.2]
    js["properties"]["timeseries"] = js["properties"]["timeseries"][:40]
    with pytest.raises(ValueError):
        S.parse_noruega(js, AHORA)


def test_smn_solo_dias_completos():
    txt = (MUESTRA / "smn.txt").read_text("utf-8")
    e = S.parse_smn(txt)["CORRIENTES_AERO"]
    assert list(e) == ["2026-12-29", "2026-12-30", "2026-12-31", "2027-01-01", "2027-01-02"]
    assert round(sum(e[d] for d in ("2026-12-30", "2026-12-31", "2027-01-01"))) == 26
    sin = txt.replace("  31/DIC/2026 09Hs.", "  xx", 1)
    assert "2026-12-31" not in S.parse_smn(sin)["CORRIENTES_AERO"]
    with pytest.raises(ValueError):
        S.parse_smn("mantenimiento")
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("p.txt", txt)
    assert set(S.smn(S.zonas(), AHORA, lambda *_: b.getvalue())) == {"local"}


def con_servicios(noaa=30.0, noruega=30.0):
    dias = [(date(2026, 12, 30) + timedelta(days=k)).isoformat() for k in range(7)]
    mm = {k: {z: dict.fromkeys(dias, v / 3) for z in S.zonas()} for k, v in (("noaa", noaa), ("noruega", noruega)) if v is not None}
    return {**INS, "lluvia_servicios": {"at": AHORA.isoformat(timespec="minutes"), "mm": mm}}


def test_la_chance_sube_con_los_milimetros_y_no_se_inventa():
    v = [S.revisar(con_servicios(x, x), AHORA)["zones"]["local"]["3"]["some_pct"] for x in (0, 10, 25, 80)]
    assert v == sorted(v) and v[0] <= 10 and v[-1] >= 90
    uno = S.revisar(con_servicios(30, None), AHORA)["zones"]["local"]["3"]
    assert uno["some_pct"] is not None and "noruega" not in uno["mm"]  # con uno solo hay otra receta, medida aparte
    nada = S.revisar(INS, AHORA)["zones"]["local"]["3"]
    assert nada["some_pct"] is None and nada["much_pct"] is None and nada["some_usual_pct"] > 0
    pasado = S.revisar(con_servicios(), AHORA + timedelta(days=3))["zones"]["local"]
    assert pasado["7"]["some_pct"] is None  # faltan días: no se completa con ceros


def test_se_muestra_el_promedio_y_entre_cuanto_y_cuanto():
    ins = con_servicios(15, 63)
    x = S.revisar(ins, AHORA)["zones"]["local"]["3"]
    assert (x["best_mm"], x["best_by"], x["low_mm"], x["high_mm"]) == (39, ["noaa", "noruega"], 15, 63)
    assert x["text"].startswith(f"Unos 39 mm en 3 días. Los servicios dan entre 15 y {x['high_mm']} mm. Chance de ")
    solo = S.revisar(INS, AHORA)["zones"]["local"]["3"]
    assert solo["best_by"] == ["open_meteo"] and solo["best_mm"] == INS["rain"]["local"]["next3_mm"]
    vacio = S.revisar({}, AHORA)["zones"]["local"]["3"]
    assert vacio["best_mm"] is None and vacio["text"] is None
    e = construir(ins, CALIB, AHORA)
    fila = next(r for r in e["rain_matrix"] if r["id"] == "local")
    assert (fila["next3_mm"], fila["next3_low_mm"], fila["next3_text"]) == (39, 15, x["text"])
    validar(e)


def test_un_servicio_viejo_no_se_hace_pasar_por_nuevo():
    ins = con_servicios(15, 63)
    ins["lluvia_servicios"]["at_by"] = {"noaa": AHORA.isoformat(), "noruega": (AHORA - timedelta(hours=40)).isoformat()}
    x = S.revisar(ins, AHORA)["zones"]["local"]["3"]
    assert x["best_mm"] == 15 and "noruega" not in x["mm"]
    ls = {"mm": {"noaa": {"x": {"2026-12-10": 1, "2026-12-28": 2, "2026-12-30": 3}}}, "at": None}
    S.sumar_captura(ls, "noaa", {"x": {"2026-12-30": 9}}, AHORA)
    assert ls["mm"]["noaa"]["x"] == {"2026-12-28": 2, "2026-12-30": 9} and ls["at_by"]["noaa"][:10] == "2026-12-29"


def con_open_meteo(ultimo_dia, **k):
    """La lluvia de Open-Meteo emitida 15 días antes de 'ultimo_dia': 9 mm por día."""
    ini = date.fromisoformat(ultimo_dia) - timedelta(days=25)
    dias = {(ini + timedelta(days=j)).isoformat(): 9.0 for j in range(26)}
    af = [s["id"] for r in S.leer("subcuencas.json")["rios"].values() for s in r]
    return {**CUENTA, "lluvia_servicios": con_servicios(**k)["lluvia_servicios"], "lluvia_afluentes": {**CUENTA["lluvia_afluentes"], "prevista": dict.fromkeys(af, dias)}}


def test_si_open_meteo_falla_la_cuenta_sigue_y_se_dice():
    hoy, ayer, vieja = (S.para_la_cuenta(con_open_meteo(d), AHORA) for d in ("2027-01-13", "2027-01-12", "2027-01-11"))
    assert hoy[1] == {"used": ["open_meteo"], "issued": "2026-12-29", "text": None}
    assert ayer[1]["used"] == ["open_meteo"] and "de ayer" in ayer[1]["text"]
    assert vieja[1]["used"] == ["noaa", "noruega"] and "último dato es del 27/12" in vieja[1]["text"]
    for i, d in vieja[0]["prevista"].items():
        assert d["2026-12-29"] == 9 and [d[k] for k in sorted(d) if k > "2026-12-29"] == [10.0] * 7, i
    for k, texto in (({"noruega": None}, "sale de NOAA"), ({"noaa": None, "noruega": None}, "lluvia típica del mes")):
        ins = con_open_meteo("2027-01-05", **k)
        assert texto in S.para_la_cuenta(ins, AHORA)[1]["text"]
        e = construir(ins, CALIB, AHORA)  # la página sale igual, con la curva y el aviso
        c = next(c for c in e["cities"] if c["id"] == "corrientes")
        assert len(c["own"]["points"]) >= 16 and texto in json.dumps(e, ensure_ascii=False) and e["basin"]["rain_used"]["text"]
        validar(e)


def test_sin_cupo_no_se_insiste(monkeypatch):
    pedidos = []

    def abrir(r, timeout):
        pedidos.append(r.full_url)
        raise urllib.error.HTTPError(r.full_url, 429, "x", {}, None)
    monkeypatch.setattr(fu.urllib.request, "urlopen", abrir)
    monkeypatch.setattr(fu, "SIN_CUPO", {})
    for _ in range(3):
        with pytest.raises(RuntimeError, match="429"):
            fu.bajar(fu.METEO + "?x")
    assert len(pedidos) == 1


def test_donde_no_le_gano_a_la_historia_no_se_muestra():
    p = S.leer("prob_lluvia.json")
    r = S.revisar(con_servicios(90, 90), AHORA)["zones"]
    for z in r:
        for n in ("3", "7"):
            for k, u in (("some_pct", 15), ("much_pct", 50)):
                assert (r[z][n][k] is not None) == (f"{n}_{u}" in p["sirve"][z])
    assert r["pantanal"]["3"]["much_pct"] is None


def test_la_chance_medida_cumple_lo_que_dice():
    for clave, x in S.leer("prob_lluvia.json")["medido"]["chance"].items():
        assert x["promedio"]["brier"] < x["promedio"]["brier_historia"], clave
        assert all(abs(d - q) <= 15 for d, q, *_ in x["promedio"]["dijo_paso_dias_temporadas"]), clave


def test_coinciden():
    assert S.coinciden([70, 63, 26, 15]) is False and S.coinciden([12, 17, 11]) is True and S.coinciden([60, 90]) is True and S.coinciden([5]) is None


def test_foto_diaria_una_por_dia(tmp_path):
    p = tmp_path / "g.json"
    ins = con_servicios()
    assert S.guardar(ins, AHORA, p) and not S.guardar(ins, AHORA, p)
    d = json.loads(p.read_text("utf-8"))["dias"]["2026-12-29"]
    assert d["noaa"]["local"] == [10.0] * 7
    assert not S.guardar(ins, AHORA + timedelta(days=1), p)  # servicios de ayer: no se guardan como si fueran de hoy


def test_un_dia_sin_dato_no_es_un_dia_seco():
    d = {"time": list(range(18)), "precipitation_sum": [1] * 15 + [None] + [1] * 2, "precipitation_probability_max": [0] * 18}
    with pytest.raises(ValueError):
        fu.parse_lluvia([{"daily": d}])
    c = Cuenca({**INS, "lluvia_afluentes": {"medida": {"iguazu": {"2026-12-27": 0.0}}, "prevista": {}}}, INS["series"], date(2026, 12, 28))
    assert c.pasado["iguazu"][-1] is None and c.lleno["iguazu"][-1] > 3 and c.lleno["iguazu"][-2] == 0


def test_a_cada_ciudad_solo_la_lluvia_que_le_llega():
    paraguay = {c: [r for r in CAL if r["id"].startswith("paraguay") and c in r["lag_by_city"]] for c in ("asuncion", "clorinda", "formosa", "corrientes")}
    assert all(len(r) == 1 for r in paraguay.values())
    for c in ("asuncion", "clorinda", "formosa"):  # el Tebicuary desemboca abajo de Formosa; Asunción está en 25,3° S
        assert all(lat >= -25.4 for lat, _ in paraguay[c][0]["points"])
    assert min(lat for lat, _ in paraguay["corrientes"][0]["points"]) < -26.5


def test_si_los_servicios_no_coinciden_se_dice():
    fila = [{"id": "local", "local": True, "lag_by_city": {"corrientes": [0, 3]}, "last5_mm": 51, "next3_mm": 70}]
    control = lambda mm: {"zones": {"local": {"3": {"mm": mm, "agree": S.coinciden(mm.values()), "best_by": ["noaa"]}}}}  # noqa: E731
    c = {"id": "corrientes", "name": "Corrientes"}
    assert "dan entre 15 y 70 mm" in porque.lluvias(c, fila, control({"open_meteo": 70, "noaa": 15}))
    assert "no coinciden" not in porque.lluvias(c, fila, control({"open_meteo": 70, "noaa": 60})) and "no coinciden" not in porque.lluvias(c, fila)


def test_al_cambiar_el_dia_se_vuelve_a_pedir_la_lluvia():
    t = lambda x: datetime.fromisoformat(x + "-03:00")  # noqa: E731
    assert S.toca_pedir(None, t("2027-01-02T00:10"))
    assert S.toca_pedir("2027-01-01T22:57-03:00", t("2027-01-02T00:10"))  # pasó una hora, pero es otro día
    assert not S.toca_pedir("2027-01-02T00:10-03:00", t("2027-01-02T03:10"))
    assert S.toca_pedir("2027-01-02T00:10-03:00", t("2027-01-02T06:10"))
