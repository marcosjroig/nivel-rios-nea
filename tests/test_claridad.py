"""Lo que un vecino tiene que entender sin ayuda: a quién llamar, de cuándo es el dato y qué fuente falló."""
import copy
import json
import re
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import estado as est  # noqa: E402
import fetch_and_balance as fb  # noqa: E402
import fuentes as fu  # noqa: E402
from reglas import REGLAS  # noqa: E402

AHORA = datetime.fromisoformat("2026-12-29T10:26:00-03:00")
CAL = json.loads((RAIZ / "data/calibracion.json").read_text("utf-8"))
INS = json.loads((RAIZ / "tests/insumos_prueba.json").read_text("utf-8"))
HTML, JS = ((RAIZ / "web" / f).read_text("utf-8") for f in ("index.html", "app.js"))
REAL = est.construir(copy.deepcopy(INS), CAL, AHORA)


def textos(o):
    if isinstance(o, dict):
        return " ".join(textos(v) for k, v in o.items() if k != "outlook")  # lo que dijo el INA no se toca
    return " ".join(textos(x) for x in o) if isinstance(o, list) else o if isinstance(o, str) else ""


def correr(monkeypatch, caidas):
    """Corre la actualización; fallan las fuentes cuyo nombre empieza con algo de 'caidas'."""
    ins = copy.deepcopy(INS)

    def bajar(url, **k):
        raise RuntimeError("sin red")

    monkeypatch.setattr(fu, "bajar", bajar)
    reg = fb.actualizar(ins, CAL, AHORA)
    for r in reg:
        r["ok"] = not r["name"].startswith(caidas)
    return est.construir(ins, CAL, AHORA, "parcial", reg)


def test_el_aviso_dice_que_hacer_y_a_quien_llamar():
    aviso = re.sub(r"<[^>]+>", "", re.search(r'<p class="aviso".*?</p>', HTML, re.S)[0])
    assert "No reemplaza los partes ni las alertas oficiales" in aviso
    assert "Esta página no ordena evacuar. Si Defensa Civil te avisa o ves que el agua se acerca, salí. En Argentina: 103." in aviso
    for x in REGLAS["emergencias"].values():
        assert f'href="tel:{x["telefono"]}"' in HTML


def test_el_telefono_es_el_del_pais_de_la_ciudad():
    for c in REAL["cities"]:
        pais, tel = ("Paraguay", "911") if c["id"] == "asuncion" else ("Argentina", "103")
        assert (c["emergency"]["country"], c["emergency"]["phone"]) == (pais, tel)
        assert tel in next(n for n in REAL["nodes"] if n["id"] == c["id"])["easy"][-1]["text"] or c["id"] == "posadas"


def test_no_se_dice_sale_de_evacuacion():
    t = textos(REAL)
    assert not re.search(r"(sale|salida|saldría) de evacuación|nivel de evacuación", t, re.I)
    assert "Bajaría de la marca de evacuación" in t
    assert "Sale de evacuación" not in JS and "Cuándo habrá bajado de la marca de evacuación" in JS


def test_los_cambios_llevan_las_fechas_de_las_lecturas():
    n = next(n for n in REAL["nodes"] if n["id"] == "corrientes")
    assert "Entre el 27 y el 28/12 subió 4 cm" in n["easy"][0]["text"]
    assert not re.search(r"\bayer\b", textos(REAL["nodes"]))


def test_la_lluvia_de_satelite_no_dice_medido():
    assert {r["kind"] for r in REAL["rain_matrix"]} <= {"modelo", "muestra", "sin_dato"}
    assert 'api: "Medido"' in JS and '"API"' not in JS


def test_dato_viejo_horas_sale_de_reglas():
    assert est.TTL_H == REAL["headline"]["ttl_h"] == REGLAS["dato_viejo_horas"]
    assert "TTL_H = REGLAS" in (RAIZ / "scripts/estado.py").read_text("utf-8")


def test_solo_se_listan_las_fuentes_que_se_usan():
    ins = copy.deepcopy(INS)
    for r in ins["rain"].values():
        r["source"] = "open_meteo"
    e = est.construir(ins, CAL, AHORA)
    assert not {"muestra", "prefectura"} & set(e["sources"])
    assert {"ina_a5", "ons", "open_meteo", "noaa", "municipio", "estimacion"} <= set(e["sources"])
    usadas = {f["source"] for n in e["nodes"] for f in n["technical"]} | {r["source"] for c in e["cities"] for r in c["references"]}
    assert usadas <= set(e["sources"])


def test_si_solo_falla_noticias_no_se_avisa_arriba(monkeypatch):
    e = correr(monkeypatch, ("Noticias", "INA pronóstico"))
    fb.validar(e)
    assert e["fetch_warning"] is None
    assert [r["what"] for r in e["fetch_log"] if not r["ok"]] == ["noticias", "pronóstico oficial de Corrientes"]


def test_si_falla_una_fuente_de_la_cuenta_se_dice_cual_y_de_cuando(monkeypatch):
    e = correr(monkeypatch, ("INA h_corrientes",))
    assert e["fetch_warning"] == "No respondió el INA: altura de Corrientes. Usamos el último dato válido, del 28/12."
    e = correr(monkeypatch, ("INA ", "ONS"))
    assert e["fetch_warning"].startswith("No respondió el INA: altura de Corrientes, altura de Formosa y ")
    assert "No respondió la ONS de Brasil: caudal de Itaipú" in e["fetch_warning"]
