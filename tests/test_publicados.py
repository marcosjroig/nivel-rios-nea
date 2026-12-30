"""Lo que dijimos y lo que pasó: se guarda lo publicado, no crece sin límite y no se confunde con lo rehecho después."""
import copy
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import cuenca as cu  # noqa: E402
import fetch_and_balance as fb  # noqa: E402
import publicados as P  # noqa: E402
from estado import construir  # noqa: E402
from reglas import REGLAS  # noqa: E402

INS, CAL = (json.loads((RAIZ / f).read_text("utf-8")) for f in ("tests/insumos_cuenta.json", "data/calibracion.json"))
HOY = date(2026, 12, 28)


def estado(dia, nivel=8.0, baja=None, desde=None):
    """Un estado mínimo: el río en 'nivel' y un pronóstico de 1 cm menos por día, con 10 cm de margen."""
    desde = desde or dia
    p = [{"date": (desde + timedelta(days=k)).isoformat(), "level_m": round(nivel - k / 100, 2), "low_m": round(nivel - k / 100 - .1, 2), "high_m": round(nivel - k / 100 + .1, 2), "forecast": k <= 16} for k in range(1, 31)]
    return {"generated_at": f"{dia}T12:00-03:00", "cities": [{"id": "corrientes", "observed": [{"date": desde.isoformat(), "level_m": nivel}], "own": {"points": p}, "fall": {"agree": baja and {"date": baja}}, "ina": None}]}


def comparar(todo, alturas, ciudad="corrientes"):
    S = {**INS["series"], "h_" + ciudad: {"points": [[d, v] for d, v in sorted(alturas.items())]}}
    return P.bloque(ciudad, S, todo, cu.Cuenca(INS, INS["series"], HOY))


def test_una_entrada_por_dia_y_no_mas_de_60():
    todo = None
    for k in range(90):
        todo = P.agregar(todo, estado(HOY + timedelta(days=k)))
        todo = P.agregar(todo, estado(HOY + timedelta(days=k), 7.0))  # la segunda del día reemplaza a la primera
    assert len(todo["days"]) == REGLAS["publicado"]["guardar_dias"] == 60 and max(todo["days"]) == (HOY + timedelta(days=89)).isoformat()
    assert all(x["cities"]["corrientes"]["level"] == 7.0 and len(x["cities"]["corrientes"]["cm"]) == 16 for x in todo["days"].values())


def test_el_archivo_es_chico_y_va_un_renglon_por_dia(tmp_path):
    e = construir(copy.deepcopy(INS), CAL, datetime.fromisoformat("2026-12-29T14:00:00-03:00"))
    todo = P.agregar(None, e)
    P.escribir(tmp_path / "p.json", todo)
    t = (tmp_path / "p.json").read_text("utf-8")
    assert json.loads(t) == json.loads(json.dumps(todo)) and len(todo["days"]["2026-12-29"]["cities"]) == 7
    assert max(map(len, t.splitlines())) < 3000  # 60 días: menos de 200 kB


def test_lo_guardado_antes_no_cambia():
    a = P.agregar(None, estado(HOY))
    copia = copy.deepcopy(a)
    b = P.agregar(a, estado(HOY + timedelta(days=1), 9.0))
    assert a == copia and b["days"]["2026-12-28"] == a["days"]["2026-12-28"]


def test_se_compara_con_lo_medido_y_se_ven_los_errores():
    todo = P.agregar(None, estado(HOY, 8.0, "2027-01-07"))
    d = lambda k: (HOY + timedelta(days=k)).isoformat()  # noqa: E731
    x = comparar(todo, {d(0): 8.0, d(1): 7.99, d(3): 7.67, d(7): 8.05, d(10): 8.20})
    assert [(f["days"], f["error_cm"], f["inside"]) for f in x["published"]] == [(7, -12, False), (3, 30, False), (1, 0, True)]
    assert "De 3 alturas que publicamos y ya se midieron, 1 quedó dentro del margen" in x["text"] and "La peor: 30 cm de más" in x["text"]
    assert x["claims"] == [{"said": d(0), "for": d(10), "than_m": 8.0, "measured_m": 8.2, "ok": False}] and "se cumplió 0" in x["text"]


def test_la_misma_lectura_publicada_dos_dias_cuenta_una_vez():
    todo = P.agregar(P.agregar(None, estado(HOY)), estado(HOY + timedelta(days=1), desde=HOY))
    assert len(comparar(todo, {"2026-12-28": 8.0, "2026-12-29": 8.0})["published"]) == 1


def test_lo_que_todavia_no_paso_no_se_compara():
    x = comparar(P.agregar(None, estado(HOY)), {"2026-12-28": 8.0})
    assert x["published"] == [] and x["claims"] == [] and "Todavía no hay ninguno para comparar" in x["text"]


def test_lo_rehecho_lo_dice_siempre_y_va_aparte():
    e = construir(copy.deepcopy(INS), CAL, datetime.fromisoformat("2026-12-29T14:00:00-03:00"))
    for c in e["cities"]:
        t = c["track"]
        assert t["published"] == [] and bool(t["redone"]) == (c["id"] in REGLAS["modelo"])
        if t["redone"]:
            assert t["redone_text"].startswith("Rehecho después") and "con la lluvia que de verdad cayó" in t["redone_text"]
            assert {f["days"] for f in t["redone"]} == {7} and "inside" not in t["redone"][0]
            assert max(abs(f["error_cm"]) for f in t["redone"]) == int(re.search(r"La peor: (\d+) cm", t["redone_text"])[1])  # el peor error se dice


def test_lo_que_calculo_el_ina():
    todo = {"days": {}, "ina": {"2026-12-22": [["2026-12-29", 7.9, 8.35, 8.5], ["2027-01-05", 7.6, 7.82, 8.4]]}}
    x = comparar(todo, {"2026-12-28": 8.27, "2026-12-29": 8.31})
    assert [(f["said"], f["for"], f["error_cm"], f["inside"]) for f in x["ina"]] == [("2026-12-22", "2026-12-29", 4, True)]
    assert x["ina_text"] == "El INA: el 22/12 calculó 8,35 m para el 29/12 y midió 8,31."


def actualizar(monkeypatch, tmp_path, *args):
    for p in ("insumos.json", "calibracion.json", "subcuencas.json"):
        (tmp_path / p).write_text((RAIZ / ("tests/insumos_cuenta.json" if p == "insumos.json" else "data/" + p)).read_text("utf-8"), "utf-8")
    monkeypatch.setattr(fb, "DATA", tmp_path)
    monkeypatch.setattr(fb, "PUBLICADO", tmp_path / "pronosticos_publicados.json")
    monkeypatch.setattr(fb, "actualizar", lambda ins, cal, ahora: [])
    monkeypatch.setattr(fb.servicios_lluvia, "guardar", lambda *a: None)
    monkeypatch.setattr(sys, "argv", ["x", "--ahora", "2026-12-29T14:00:00-03:00", *args])
    fb.main()


def test_cada_actualizacion_guarda_y_rehacer_sin_red_no(monkeypatch, tmp_path):
    actualizar(monkeypatch, tmp_path, "--offline")
    assert not (tmp_path / "pronosticos_publicados.json").exists() and not (tmp_path / "history").exists()
    (tmp_path / "estado_parana.json").unlink()
    actualizar(monkeypatch, tmp_path)
    assert list(json.loads((tmp_path / "pronosticos_publicados.json").read_text("utf-8"))["days"]) == ["2026-12-29"]
