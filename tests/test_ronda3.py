"""Título, casita, recuadros, pruebas, aviso de altura y renovación de la página abierta. Mira el código, sin red ni navegador."""
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
sys.path.insert(0, str(RAIZ / "tests"))
import version  # noqa: E402

HTML, JS, CSS = ((RAIZ / "web" / f).read_text("utf-8") for f in ("index.html", "app.js", "estilo.css"))
CURVA = JS[JS.index("const de10 ="):JS.index('$("porque").innerHTML')]
PRUEBAS = JS[JS.index("function pruebas(c)"):JS.index("let devolver =")]


def sin_etiquetas(t):
    return re.sub(r"<[^>]+>", "", t).strip()


# ---------- título
def test_el_titulo_dice_lo_mismo_en_todos_lados():
    t = {re.search(r"<title>(.*?)</title>", HTML)[1], re.search(r'og:title" content="(.*?)"', HTML)[1], re.search(r'<h1 id="titulo">(.*?)</h1>', HTML)[1]}
    assert len(t) == 1, t
    assert "document.title" not in JS and '$("titulo")' not in JS  # nadie lo cambia después
    assert (RAIZ / "README.md").read_text("utf-8").startswith(f"# {t.pop()}\n")


def test_la_descripcion_dice_lo_mismo_en_todos_lados():
    d = set(re.findall(r'(?:name="description"|og:description"|claude:search") content="(.*?)"', HTML)) | {sin_etiquetas(re.search(r'<p id="desc">(.*?)</p>', HTML)[1])}
    assert len(d) == 1, d
    assert len(re.findall(r'(?:name="description"|og:description")', HTML)) == 2
    corta = sin_etiquetas(re.search(r'<p id="desc">(.*?)<span class="solo-pc">', HTML)[1])
    assert corta.count(".") == 1 and corta.endswith(".") and re.search(r"\.movil[^{}]*\.solo-pc[^{}]*\{display:none", CSS)  # en celular, solo la primera oración


def test_lo_que_el_dueno_no_quiere_de_titulo():
    assert not re.search(r"\bNEA\b|Cómo viene el río", HTML + re.sub(r"//.*", "", JS))


# ---------- recuadros
def test_menos_de_ocho_no_se_muestra():
    assert "n >= 8 && n <= 10 ?" in CURVA and "ac.of_10 >= 8" in CURVA and "fr.of_10 >= 8" in CURVA and "segura(caida.minus_1m)" in CURVA and "segura(caida.below_evac)" in CURVA
    assert JS.count("</span>Qué tan seguro: <b>") == 1 and "% seguro" not in JS  # una sola forma de decirlo


def test_el_punto_mas_alto_usa_el_tope_medido():
    assert "top8_m" in CURVA and not re.search(r"top_m|\bpk\??\.(pct|sure)|peak\??\.(pct|sure)", JS)
    assert "t8 != null ? `. No pasaría de" in CURVA and "t8 != null && !pk.falling ? 8 : 0" in CURVA  # sin tope no hay puntitos


# ---------- pruebas
def test_el_porque_va_pegado_a_la_curva_y_sin_datos_no_deja_hueco():
    assert HTML.index('id="curva"') < HTML.index('id="ojo"') < HTML.index('id="baja"') < HTML.index('id="hitos"')
    assert "pb?.short?.length ?" in CURVA and "esc(pb.title)" in CURVA
    assert re.search(r"#baja:empty|:is\([^)]*#baja[^)]*\):empty", CSS) and 'if (!x) return "";' in PRUEBAS


def test_las_pruebas_muestran_todo_lo_que_hay():
    for x in ("x.lines", "x.rivers", "x.measured", "x.if_rain", "x.rain", "x.ina", "x.unknown", "k.published", "k.claims", "k.redone", "k.text"):
        assert x in PRUEBAS, x


def test_lo_publicado_y_lo_rehecho_no_se_mezclan():
    assert "tabla(DIJO, k.published" in PRUEBAS and "tabla(HARIA, k.redone" in PRUEBAS and "<h3>Rehecho después</h3>" in PRUEBAS and '"Habría dicho"' in PRUEBAS
    assert PRUEBAS.index("k.published") < PRUEBAS.index("k.redone") and not re.search(r"concat|\.\.\.k\.|reduce", PRUEBAS)  # ni juntos ni promediados
    assert "Math.abs(cm)} cm de ${cm > 0" in PRUEBAS and "no se cumplió" in PRUEBAS  # los errores, tal cual


# ---------- altura no confiable
def test_si_la_altura_no_es_confiable_hay_un_solo_aviso_y_ninguna_fecha_segura():
    assert HTML.count('id="ojo"') == 1 and "!confiable ? `Ojo: ${pb.number_text" in CURVA and "medible && confiable ? hito(\"Punto más alto\"" in CURVA
    rec = JS[JS.index("function avisoRecord"):JS.index("const origen =")]
    assert 'number_ok === false ? ".</strong> No podemos decir qué día."' in rec


# ---------- casita y autor
def test_la_casita_esta_siempre():
    for i, fin in (("barra", "</header>"), ("hoja", "</dialog>"), ("mini", "</dialog>"), ("panel", "</aside>")):
        a = HTML.index(f'id="{i}"')
        assert "data-inicio" in HTML[a:HTML.index(fin, a)], i
    assert len(re.findall(r'class="casa"[^>]*data-inicio[^>]*aria-label="Inicio', HTML)) == HTML.count("data-inicio") == 4
    assert re.search(r"#barra\{position:sticky;top:0", CSS) and re.search(r"\.casa\{[^}]*width:44px;height:44px", CSS)


def test_sin_direccion_no_hay_renglon_del_autor():
    assert '<p id="autor" hidden></p>' in HTML and JS.count("const LINKEDIN = ") == 1 and "Marcos Roig" not in HTML
    linea = next(x for x in JS.splitlines() if "test(LINKEDIN)" in x)
    assert '$("autor").hidden = false' in linea and "Hecha por" in linea


# ---------- lo que encontró el tester
def test_la_lluvia_de_rio_arriba_es_la_que_le_llega_a_la_ciudad():
    assert "x.local || x.lag_by_city[c.id]" in JS
    e = json.loads((RAIZ / "data" / "history" / "2026-12-30.json").read_text("utf-8"))
    llega = {c["id"]: {x["id"] for x in e["rain_matrix"] if not x["local"] and x["lag_by_city"].get(c["id"])} for c in e["cities"]}
    assert all(llega[c] and all(x.startswith("paraguay") for x in llega[c]) for c in ("formosa", "clorinda", "asuncion"))
    assert not any(x.startswith("paraguay") for c in ("posadas", "itati") for x in llega[c])


def test_el_mapa_y_el_cuadro_dicen_los_mismos_cm_por_dia():
    m = JS[JS.index("function mapa("):]
    assert "ritmo(" in m[:m.index("\n  }\n")] and "cm/día" in m[:m.index("\n  }\n")] and JS.count("const ritmo = ") + JS.count("function ritmo(") == 1


# ---------- renovación
def sitio(tmp_path, extra=""):
    web, s = tmp_path / "web", tmp_path / "sitio"
    for d in (web, s):
        d.mkdir(exist_ok=True)
        for f in ("index.html", "app.js", "estilo.css"):
            (d / f).write_text((RAIZ / "web" / f).read_text("utf-8") + (extra if f == "estilo.css" else ""), "utf-8")
    return s, web


def test_la_huella_cambia_con_el_diseno_y_no_con_los_datos(tmp_path):
    s, web = sitio(tmp_path)
    a = version.sellar(s, web)
    (s / "data").mkdir()
    (s / "data" / "estado_parana.json").write_text("{}")
    assert version.sellar(s, web) == a == version.huella(web)
    pagina = (s / "index.html").read_text("utf-8")
    assert json.loads((s / "version.json").read_text()) == {"version": a} and f'<meta name="version" content="{a}">' in pagina
    assert f'src="app.js?v={a}"' in pagina and f'href="estilo.css?v={a}"' in pagina
    s, web = sitio(tmp_path, "\n/* otro */")
    assert version.sellar(s, web) != a


def test_se_sella_al_publicar_y_en_el_codigo_va_vacia():
    y = (RAIZ / ".github" / "workflows" / "update.yml").read_text("utf-8")
    assert y.index("web") < y.index("python scripts/version.py _site") < y.index("upload-pages-artifact")
    assert '<meta name="version" content="">' in HTML


def test_la_pagina_abierta_nunca_recarga_en_bucle():
    r = JS[JS.index("const VERSION ="):JS.index("function volverAlLugar")]
    assert "if (!VERSION) return" in r and r.count("location.reload()") == 1
    assert r.index('getItem("renovada") === nueva) return') < r.index('setItem("renovada", nueva)') < r.index("location.reload()")
    assert "!abierta() && !sel && (document.hidden ||" in r and r.count("!libre()") == 2 and '"vuelta"' in r


def test_la_explicacion_no_da_fechas_con_menos_de_8_de_10():
    import porque
    ch = lambda *n: {"chances": [{"date": f"2027-0{m}-14", "of_10": x} for m, x in enumerate(n, 1)]}  # noqa: E731
    t = porque.por_fecha({"minus_1m": ch(6, 7, 9), "below_evac": ch(3, 6, 7)})
    assert "14 de marzo" in t and "9 de cada 10" in t and "enero" not in t and "marca" not in t
    assert porque.por_fecha({"minus_1m": None, "below_evac": ch(3)}) is None


def test_si_la_cuenta_no_es_confiable_no_hay_fechas_ni_alturas():
    from test_textos import ciudad, estado
    e = estado()
    vistos = 0
    for i in ("formosa", "clorinda", "asuncion"):
        c = ciudad(e, i)
        if (c["fall"].get("evidence") or {}).get("number_ok") is not False:
            continue
        vistos += 1
        t = c["why"]["curve"][0]["text"] + " " + next(x["text"] for n in e["nodes"] if n["id"] == i for x in n["easy"] if x["title"] == "Cuándo baja")
        assert "No sabemos" in t and "puede crecer" not in t and "de enero" not in t, t
        assert not any(x["title"].startswith("Lo que puede pasar") for x in c["why"]["curve"])
    assert vistos
    assert "k.evidence?.number_ok === false) return []" in JS
