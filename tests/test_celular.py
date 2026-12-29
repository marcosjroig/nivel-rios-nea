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


def test_en_computadora_estan_todos_los_cuadros():
    titulos = re.findall(r"<section[^>]*>\s*<div class=\"ch\"><h2[^>]*>([^<]+)", HTML)
    assert titulos == ["Mapa del río", "Los afluentes", "Represas y caudales", "De dónde sale cada dato", "Hoy", "Lo que viene de río arriba",
                       "Lluvias y tiempo de llegada", "Qué pasará", "El Niño y las crecidas pasadas", "En las noticias"]


def test_en_celular_hoy_y_que_pasara_se_mueven_de_verdad():
    assert 'izq.prepend($("ahora"), $("pronostico"), $("cviene"), $("clluvias"))' in JS
    assert HTML.index('id="curva"') < HTML.index('id="hitos"') < HTML.index('id="frase"')
    assert not re.search(r"[;{]order:", CSS), "con CSS el teclado y el lector de pantalla quedarían en otro orden"
    assert "pedida por el dueño el 29/12/2026" in LEEME


def test_el_celular_se_detecta_solo_y_se_reacomoda_al_girar():
    assert 'matchMedia("(max-width:600px),(max-width:1000px) and (pointer:coarse)")' in JS  # parado, acostado y tableta parada
    assert "cel.onchange" in JS and "if (E && !abierta()) pintar()" in JS
    assert 'classList.toggle("movil", cel.matches)' in JS


def test_los_numeros_de_la_vista_corta_salen_de_reglas():
    v = est.REGLAS["vista"]
    m = re.search(r"DIAS_PROMEDIO = (\d+), DIAS_CURVA = (\d+), LLUVIA_ALGO = (\d+), LLUVIA_MUCHA = (\d+)", JS)
    assert [int(x) for x in m.groups()] == [v["dias_promedio"], v["dias_curva_celular"], v["lluvia_3_dias_mm"]["algo"], v["lluvia_3_dias_mm"]["mucha"]]


def test_cada_boton_abre_un_texto_que_existe():
    hojas = re.search(r"const HOJAS = \{(.*?)\};", JS, re.S)[1]
    claves = set(re.findall(r"(\w+): \[", hojas))
    pedidas = set(re.findall(r'abre\("(\w+)"', JS))
    assert claves == pedidas  # ni un botón sin texto ni un texto sin botón
    for ids in re.findall(r"\w+: \[\"[^\"]+\"((?:, \"\w+\")*)\]", hojas):
        for x in re.findall(r'"(\w+)"', ids):
            assert f'id="{x}"' in HTML, x


def test_lo_que_se_guarda_tiene_su_boton():
    """Nada se borra: cada cuadro largo que se saca de la vista está adentro de una ventana."""
    hojas = re.search(r"const HOJAS = \{(.*?)\};", JS, re.S)[1]
    for x in ("lectura", "porque", "gnumeros", "viene", "gafl", "grep", "glluvia", "gnino", "gnoti", "tfue"):
        assert f'"{x}"' in hojas
    assert 'id="gnumeros"' in HTML and 'curva($("curva2"), $("cinfo2"), true)' in JS  # la gráfica con todo


def test_lo_que_nunca_se_esconde_en_el_celular():
    v = JS[JS.index("function vista()"):JS.index("const HOJAS")]
    for x in ("te avisa o ves que el agua se acerca, salí.", "Esta página no ordena evacuar.", 'href="tel:${esc(em.phone)}"', "medido(p)", "tendencia(c.observed)", "Dato viejo", "avisoRecord(c, n)", "fr.sure", "senal()", "según la lluvia", "no medimos cuánto acierta"):
        assert x in v, x
    assert "una(c)" in JS and '"sin %, por lo mismo"' in JS


def test_las_dos_barras_son_verdad_en_las_siete_ciudades():
    """Barra 1: empieza el punto más alto. Barra 2: el primer día que la curva pinta como bajada. Las dos salen de `fall.peak`."""
    f = JS[JS.index("function barras("):JS.index("function curva(")]
    assert "k.peak.falls?.[0]" in f and "k.peak.from" in f and "T(x.date) <= fin" in f and "!f.fall.stable" in f
    assert "Dejaría de subir" in f and "Empezaría a bajar" in f and "minus_1m" not in f
    e = est.construir(json.loads((RAIZ / "tests/insumos_prueba.json").read_text("utf-8")), json.loads((RAIZ / "data/calibracion.json").read_text("utf-8")),
                      datetime.fromisoformat("2026-12-29T10:26:00-03:00"))
    assert len(e["cities"]) == 7
    for c in e["cities"]:
        k, pts = c["fall"], c["own"]["points"]
        if k["stable"]:
            assert c["id"] == "posadas"
            continue
        if not k["peak"]["falling"] and k["peak"]["falls"]:
            assert k["peak"]["falls"][0] == next(p["date"] for p in pts if p["phase"] == "bajada")
            assert c["observed"][-1]["date"] <= k["peak"]["from"] < k["peak"]["falls"][0] <= pts[-1]["date"]


def test_el_verde_es_solo_para_la_marca_de_evacuacion():
    assert "#hitos div:last-child" not in CSS and "#hitos .marca-ev{background:#dff2e6}" in CSS
    assert re.search(r"caida\.below_evac\.sure, ' class=\"marca-ev\"'\)", JS) and JS.count("marca-ev") == 1


def test_un_dato_nuevo_no_cierra_lo_que_se_esta_leyendo():
    assert 'leyendo ? " open" : ""' in JS and "if (!abierta()) vista();" in JS


def test_las_ventanas_se_cierran_de_cuatro_maneras():
    assert HTML.count('<dialog id="') == 2 and HTML.count('class="xx" aria-label="Cerrar"') == 2  # la X; Esc viene con <dialog>
    assert 'if (t === $(id) || t.closest(".xx")) cerrarVentana()' in JS  # tocar afuera
    assert "if (abierta()) cerrarVentana(); // Atrás del teléfono" in JS
    assert "focus({ preventScroll: true })" in JS


def test_en_computadora_la_altura_y_la_curva_van_arriba():
    """El menú ya no está: lo que abría son botones, y test_cada_boton_abre_un_texto_que_existe los revisa."""
    assert "<nav" not in HTML
    assert 'izq.prepend($("ahora"), $("ruta"), $("cmas")); der.prepend($("pronostico"), $("cviene")); der.after($("clluvias"))' in JS
    for x in ("afluentes", "represas", "elnino", "fuentes"):
        assert re.search(rf'class="card guardado" id="{x}"', HTML) and f'abre("{x}"' in JS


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
        assert p["mode"] == "api"
        assert p["source_name"].split(",")[0] == ("DMH Paraguay" if c["id"] == "asuncion" else "INA")


def test_las_tablas_anchas_avisan_que_siguen():
    assert HTML.count('<div class="scroll"') == len(re.findall(r'nota sigue"[^>]*>[^<]+</p><div class="scroll"', HTML)) == 5
