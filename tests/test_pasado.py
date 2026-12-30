"""El pasado se corrige una sola vez: original + correcciones, leído siempre por la misma función."""
import json
import re
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import pasado  # noqa: E402
from reglas import REGLAS  # noqa: E402

LISTA = pasado.correcciones()
C = {"series": "h_a", "from": "2020-01-02", "before": [2.0, 3.0], "after": [2.5, None]}


def test_cambia_solo_lo_anotado():
    assert pasado.aplicar([1.0, 2.0, 3.0, 4.0], "2020-01-01", "h_a", [C]) == ([1.0, 2.5, None, 4.0], [])
    assert pasado.aplicar([1.0, 2.0, 3.0, 4.0], "2020-01-01", "h_b", [C]) == ([1.0, 2.0, 3.0, 4.0], [])


def test_no_corrige_dos_veces_ni_pisa_un_dato_nuevo():
    una = pasado.aplicar([1.0, 2.0, 3.0, 4.0], "2020-01-01", "h_a", [C])[0]
    assert pasado.aplicar(una, "2020-01-01", "h_a", [C]) == (una, [])
    assert pasado.aplicar([1.0, 7.0, 3.0], "2020-01-01", "h_a", [C]) == ([1.0, 7.0, None], ["2020-01-02"])  # el original cambió: se respeta y se avisa


def test_cada_correccion_dice_que_por_que_quien_y_cuando():
    assert len({c["id"] for c in LISTA}) == len(LISTA) > 50
    for c in LISTA:
        n = (date.fromisoformat(c["to"]) - date.fromisoformat(c["from"])).days + 1
        assert len(c["before"]) == len(c["after"]) == n, c["id"]
        assert c["status"] in ("aprobada", "dudosa") and all(c[k] for k in ("reason", "source", "checked_by", "checked_at", "kind")), c["id"]


def test_los_originales_siguen_como_se_bajaron():
    a, q = pasado.alturas(False), pasado.caudales(False)
    for c in LISTA:
        s, d = (a["yacyreta_m3s"], a["from"]) if c["series"] == "q_yacyreta_out" else (a["levels"][c["series"][2:]], a["from"]) if c["series"][0] == "h" else (q["flow"][c["series"][2:]], q["from"])
        assert pasado.aplicar(s, d, c["series"], [c])[1] == [], c["id"]


def test_la_dudosa_no_se_aplica_y_la_aprobada_si():
    a, b = pasado.alturas(False), pasado.alturas()
    dia = lambda x, p, f: x["levels"][p][(date.fromisoformat(f) - date.fromisoformat(x["from"])).days]  # noqa: E731
    assert dia(a, "rosario", "1993-06-01") is not None and dia(b, "rosario", "1993-06-01") is None
    assert dia(b, "iguazu", "2014-06-10") == 38.6
    assert dia(b, "clorinda", "2015-11-20") == dia(a, "clorinda", "2015-11-20") is not None
    assert dia(b, "corrientes", "1990-12-31") == dia(a, "corrientes", "1990-12-30")  # un día corrido


def test_nadie_lee_la_historia_por_su_cuenta():
    for p in (RAIZ / "scripts").glob("*.py"):
        if p.name not in ("pasado.py", "bajar_alturas.py", "bajar_caudales.py", "bajar_historia.py"):
            assert not re.search(r"(alturas|caudales)_historic[oa]s\.json|leer\(.lluvia_historica", p.read_text("utf-8")), f"{p.name}: usar pasado.alturas() o pasado.caudales()"


def test_la_cuenta_de_hoy_sigue_con_los_originales():
    assert REGLAS["historia_corregida"] is False  # se cambia recién en un reajuste medido: ver REGLAS.md


def test_el_archivo_se_puede_leer_por_linea():
    assert len((pasado.D / pasado.ARCHIVO).read_text("utf-8").splitlines()) == len(LISTA) + 2 and json.loads((pasado.D / pasado.ARCHIVO).read_text("utf-8"))["note"]


def test_las_alturas_de_prensa_no_se_dan_por_confirmadas_sin_abrir_dos_fuentes():
    d = json.loads((RAIZ / "data/alturas_de_prensa.json").read_text("utf-8"))
    for h in d["heights"]:
        date.fromisoformat(h["date"])
        assert h["place"] and h["level_m"] and all(s["url"].startswith("https://") and s["quote"] for s in h["sources"])
        n = sum(s["opened"] for s in h["sources"])
        assert h["status"] == ("confirmado" if n >= 2 else "una fuente leída" if n else "visto en el buscador, sin abrir la fuente"), h["id"]


def test_las_alturas_de_prensa_no_entran_en_ninguna_cuenta_y_alberdi_solo_en_la_fecha_de_formosa():
    for p in (RAIZ / "scripts").glob("*.py"):
        t = p.read_text("utf-8")
        assert "alturas_de_prensa" not in t, p.name
        assert "alturas_alberdi" not in t or p.name == "medir_razones.py", p.name
