"""Lo que la página promete en un celular y con mala señal. Mira el código de la página, sin red ni navegador."""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import estado as est  # noqa: E402

HTML, JS, CSS = ((RAIZ / "web" / f).read_text("utf-8") for f in ("index.html", "app.js", "estilo.css"))
LEEME, REGLAS_TXT = ((RAIZ / f).read_text("utf-8") for f in ("README.md", "REGLAS.md"))


def test_en_computadora_el_orden_no_cambia():
    titulos = re.findall(r"<section[^>]*>\s*<div class=\"ch\"><h2[^>]*>([^<]+)", HTML)
    assert titulos == ["Mapa del río", "Los afluentes", "Represas y caudales", "De dónde sale cada dato", "Hoy", "Lo que viene de río arriba",
                       "Lluvias y tiempo de llegada", "Qué pasará", "El Niño y las crecidas pasadas", "En las noticias"]


def test_en_celular_hoy_y_que_pasara_se_mueven_de_verdad():
    assert 'izq.prepend($("ahora"), $("pronostico"))' in JS
    assert not re.search(r"[;{]order:", CSS), "con CSS el teclado y el lector de pantalla quedarían en otro orden"
    assert "aprobada por el dueño el 29/12/2026" in LEEME


def test_cada_enlace_del_menu_lleva_a_una_seccion():
    menu = re.findall(r'href="#(\w+)"', re.search(r"<nav.*?</nav>", HTML, re.S)[0])
    assert menu[0] == "ahora" and all(f'id="{x}"' in HTML for x in menu)


def test_la_letra_de_internet_no_frena_la_pagina():
    letra = re.search(r"<link[^>]+fonts\.googleapis[^>]+>", HTML)[0]
    assert 'media="print"' in letra and "this.media='all'" in letra


def test_sin_senal_el_mensaje_es_para_el_vecino():
    assert "archivo suelto" not in JS and "Abrí el sitio desde un servidor" not in JS
    for x in ("Revisá la señal", "Reintentar", "Si hay peligro, llamá a emergencias", "Buscando datos nuevos", "corte.abort()"):
        assert x in JS


def test_el_origen_de_cada_altura_sale_del_dato():
    assert "Medido (INA)" not in JS and "falta la curva altura-caudal" not in JS
    e = est.construir(json.loads((RAIZ / "tests/insumos_prueba.json").read_text("utf-8")), json.loads((RAIZ / "data/calibracion.json").read_text("utf-8")),
                      datetime.fromisoformat("2026-12-29T10:26:00-03:00"))
    nodos = {n["id"]: n for n in e["nodes"]}
    for c in e["cities"]:  # la página arma la etiqueta con esta fila
        p = next(p for p in nodos[c["id"]]["provenance"] if p["data"] == "h_" + c["id"])
        assert (p["mode"] == "noticia") == (c["id"] == "asuncion")
        assert p["source_name"].split(",")[0] == ("Infobae" if c["id"] == "asuncion" else "INA")


def test_las_tablas_anchas_avisan_que_siguen():
    assert HTML.count('<div class="scroll"') == len(re.findall(r'nota sigue"[^>]*>[^<]+</p><div class="scroll"', HTML)) == 5
