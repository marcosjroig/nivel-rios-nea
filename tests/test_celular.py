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


def test_las_cinco_partes_en_el_orden_pedido():
    """Altura, mapa, curva con sus tres datos, lo que viene y lluvia. Nada más (pedidos 1 a 13 del dueño, 29/12/2026)."""
    cuerpo = HTML[HTML.index("<main>"):HTML.index("</main>")]
    assert [a or b for a, b in re.findall(r'<section (?:class="[^"]*" id="(\w+)"|id="(\w+)")', cuerpo)] == ["ahora", "ruta", "pronostico", "cviene", "clluvias"]
    assert cuerpo.index('id="curva"') < cuerpo.index('id="hitos"') < cuerpo.index('id="frase"')
    assert 'izq.append($("ahora"), $("ruta"), $("pronostico"), $("cviene"), $("clluvias"))' in JS  # se mueven de verdad
    assert not re.search(r"[;{]order:", CSS), "con CSS el teclado y el lector de pantalla quedarían en otro orden"


def test_lo_que_el_dueno_pidio_sacar_no_vuelve():
    for x in ("Para leer más", "Llamar al", "Qué hacer", "Baja un metro", "Ríos que van al", "ríos`"):
        assert x not in HTML + JS, x


def test_el_celular_se_detecta_solo_y_se_reacomoda_al_girar():
    assert 'matchMedia("(max-width:600px),(max-width:1000px) and (pointer:coarse)")' in JS  # parado, acostado y tableta parada
    assert "cel.onchange" in JS and "if (E && !abierta()) pintar()" in JS
    assert 'classList.toggle("movil", cel.matches)' in JS


def test_los_numeros_de_la_vista_corta_salen_de_reglas():
    v = est.REGLAS["vista"]
    m = re.search(r"DIAS_PROMEDIO = (\d+), DIAS_CURVA = (\d+), LLUVIA_ALGO = (\d+), LLUVIA_MUCHA = (\d+), CAMBIO_CAUDAL = ([\d.]+)", JS)
    assert [float(x) for x in m.groups()] == [v["dias_promedio"], v["dias_curva_celular"], v["lluvia_3_dias_mm"]["algo"], v["lluvia_3_dias_mm"]["mucha"], est.REGLAS["aporte_afluente"]["cambio_caudal"]]


def test_cada_i_abre_un_texto_que_existe():
    """Un solo detalle escondido por parte: de dónde sale el dato y, abajo, la explicación. Lo que se guarda no se pierde."""
    hojas = re.search(r"const HOJAS = \{(.*?)\};", JS, re.S)[1]
    claves = re.findall(r"(\w+): \[", hojas)
    assert sorted(set(claves) - {"pruebas"}) == sorted(re.findall(r'class="inf" data-hoja="(\w+)"', HTML)) == ["curva", "lluvia", "mapa", "rio"]
    assert "pruebas" in claves and 'data-hoja="pruebas">Ver las pruebas' in JS  # no es una "i": es un botón, al lado del porqué
    guardado = set(re.findall(r'"(\w+)"', re.sub(r': \["[^"]+"', "", hojas)))
    assert guardado == {"frase", "lectura", "porque", "gnumeros", "gnino", "gnoti", "viene", "gafl", "grep", "glluvia"}
    assert all(f'id="{x}"' in HTML for x in guardado) and 'curva($("curva2"), $("cinfo2"), true)' in JS  # la gráfica con todo


def test_ninguna_fuente_queda_sin_nombrar():
    f = re.search(r"const FUENTES = \{(.*?)\};", JS, re.S)[1]
    assert set(est.FUENTES) - {"noticia"} <= set(re.findall(r'"(\w+)"', f))


def test_el_cuadro_rojo_es_corto_y_se_abre_con_la_flechita():
    v = JS[JS.index("function vista()"):JS.index("const HOJAS")]
    arriba, adentro = v[v.index("<details"):v.index("</summary>")], v[v.index("</summary>"):v.index("</details>")]
    assert "Altura medida" in arriba and "dia(p.observed_at)" in arriba and "Altura del río" in arriba and "Dato viejo" in arriba and "porDia(r)" in arriba and 'class="abrir"' in arriba
    assert not re.search(r"medido\(|sobre\(|DREN|Defensa|te avisa", arriba)
    for x in ("te avisa o ves que el agua se acerca, salí.", "Esta página no ordena evacuar.", 'href="tel:${esc(em.phone)}"', "medido(p)", "tendencia(c.observed)", "sobre(c, n.main.level_m)", "DREN[dr]", "${rec}", "son el promedio de"):
        assert x in adentro, x
    assert 'altoDe === c.id && !!$("alto").querySelector("details")?.open' in v  # un dato nuevo no lo cierra


def test_lo_que_siempre_se_ve():
    v = JS[JS.index("function vista()"):JS.index("const HOJAS")]
    for x in ("senal()", '$("pagina").textContent', "No reemplaza los partes ni las alertas oficiales", "no lluvia medida", "x.next3_text", "Sin caudal medido", "matriz(c)"):
        assert x in v, x
    assert HTML.index('id="pagina"') > HTML.index("<footer>")


def test_lo_poco_seguro_no_se_muestra():
    v = JS[JS.index("const segura = (k)"):JS.index("const [res, ...det]")]
    assert "/^acertó ([89]|10) /" in v and "segura(caida.minus_1m) ?" in v and "segura(caida.below_evac) ?" in v
    assert "fr.of_10 >= 8" in v and "fr && fr.of_10 >= 8" in JS


def test_las_tres_fechas_se_entienden_solas_y_ninguna_va_sin_rango():
    assert '"Punto más alto"' in JS and '"Baja 1 metro"' in JS and "`Baja de los ${ev}`" in JS
    assert "${s.slice(8, 10)}-${s.slice(5, 7)}-${s.slice(0, 4)}" in JS and 'class="flecha"' in JS  # 28-12-2026 → 04-01-2027
    k = JS[JS.index("cuando = (k) =>"):JS.index("const hito =")]
    assert "k.estimate" in k and k.index("if (!e?.from)") < k.index("if (!e.date)") < k.index("hacia el")  # sin rango no hay fecha
    assert "después del ${fecha(e.from)}" in k and "o más tarde" in k and k.count("de10(k)]") == 2  # qué tan segura es, siempre


def test_el_reparto_del_agua_dice_lo_mismo_que_la_tabla():
    m = JS[JS.index("function matriz(c)"):JS.index("const HOJAS")]
    corto, largo = JS[JS.index("function repartoCorto()"):JS.index("function repartoLargo()")], JS[JS.index("function repartoLargo()"):JS.index("function matriz(c)")]
    assert "q = py ? null : x.main.flow_m3s" in m and "bal.paraguay.m3s" in m and "dudoso[x.mide || x.id]" in m  # nunca el caudal de Clorinda
    assert 'c.id === "corrientes" ? repartoCorto() : ""' in m and "if (!b) return" in corto and "if (!b) return" in largo
    assert "b.doubtful.map" in corto and "DEDUCIDO" in corto and "DEDUCIDO" in largo and 'DEDUCIDO = "deducido, no medido"' in JS and "casi nada" in largo


def test_cada_i_empieza_con_una_frase():
    imp = JS[JS.index("const IMPORTANTE"):JS.index("const HOJAS")]
    assert all(f"{k}: \"" in imp for k in re.findall(r'data-hoja="(\w+)"', HTML)) and "cu.innerHTML = `<p class=\"imp\">" in JS


def test_la_tabla_es_una_sola_y_va_de_mas_a_menos_agua():
    m = JS[JS.index("function matriz(c)"):JS.index("const HOJAS")]
    assert HTML.count('id="matriz"') == 1 and ".sort((a, b) => (b.q ?? -1) - (a.q ?? -1))" in m
    assert 'x.id !== "iguazu" || !ids.includes("iguazu")' in m  # el Iguazú una sola vez
    assert '"en 1 día"' in m and '"en 7 días"' in m and "viejo (" in m
    assert all(f"#matriz .{x}" in CSS for x in ("más td", "menos td"))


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
    assert  "#hitos .marca-ev{background:#dff2e6}" in CSS
    assert "...cuando(caida.below_evac), ' class=" in JS and JS.count("marca-ev") == 1


def test_un_dato_nuevo_no_cierra_lo_que_se_esta_leyendo():
    assert 'leyendo ? " open" : ""' in JS and "if (!abierta()) vista();" in JS


def test_las_ventanas_se_cierran_de_cuatro_maneras():
    assert HTML.count('<dialog id="') == 2 and HTML.count('class="xx" aria-label="Cerrar"') == 2  # la X; Esc viene con <dialog>
    assert 'if (t === $(id) || t.closest(".xx")) cerrarVentana()' in JS  # tocar afuera
    assert "if (abierta()) cerrarVentana(); // Atrás del teléfono" in JS
    assert "focus({ preventScroll: true })" in JS


def test_en_computadora_la_distribucion_es_la_de_siempre():
    assert "<nav" not in HTML
    assert 'izq.append($("ahora"), $("ruta"), $("clluvias")); der.append($("pronostico"), $("cviene"))' in JS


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


def test_la_lluvia_dice_poca_media_o_fuerte_con_su_color():
    assert '"fuerte" : v >= LLUVIA_ALGO ? "media" : "poca"' in JS and "Algo:" not in JS and '"algo"' not in JS
    css = (RAIZ / "web/estilo.css").read_text("utf-8")
    color = {(p, c): css.split(f".{p} .{c} u{{background:")[1][:7] for p in ("arriba", "ciudad") for c in ("poca", "media", "fuerte")}
    assert len(set(color.values())) == 6  # la de la ciudad no usa los colores de la que sube el río
    assert JS.index("esta lluvia sí hace subir el río") < JS.index("casi no sube el río, puede inundar calles")
