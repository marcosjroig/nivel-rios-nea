"""La altura que la página le pide directo al INA, y los avisos de atraso. Con el programa real de la página, sin red. En un navegador de verdad: tests/navegador_altura.js."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import estado as est  # noqa: E402
import fuentes as fu  # noqa: E402

JS = (RAIZ / "web" / "app.js").read_text("utf-8")
BLOQUE = JS[JS.index("  /** El día y la hora de Argentina"):JS.index("  // ------------------------------------------------------------ mapa\n")]


def correr(prueba):
    """Corre el bloque de la página en node, con el reloj fijo en el 30/12 a las 15 h y una ciudad que midió 10,55 el 29/12."""
    if not shutil.which("node"):
        pytest.skip("sin node")
    antes = """
      const AHORA = Date.parse("2026-12-30T15:00:00-03:00"); Date.now = () => AHORA; const localStorage = { getItem: () => null, setItem() {} }, document = { hidden: false };
      const T = (s) => Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)) / 864e5, dia = (s) => `${+s.slice(8, 10)}/${+s.slice(5, 7)}`, num = (v) => v.toFixed(2).replace(".", ",");
      const nodo = (id) => E.nodes.find((n) => n.id === id), grave = (n) => ["evacuacion", "record"].includes(n.status), recibir = () => { ponerVivo(); fechar(); };
      const E = { generated_at: "2026-12-30T09:08-03:00", live: LIVE,
        cities: [{ id: "formosa", observed: [{ date: "2026-12-26", level_m: 10.11 }, { date: "2026-12-28", level_m: 10.4 }, { date: "2026-12-29", level_m: 10.55 }], record: { level_m: 10.73, already: false }, own: { points: [{ date: "2026-12-30", level_m: 10.6, low_m: 10.56, high_m: 10.64 }] }, why: {}, fall: { t: "El 8/1 estaría más bajo que hoy. Ahora sube unos 15 cm por día. Para los próximos 7 días se esperan 61 mm." } }],
        nodes: [{ id: "formosa", status: "evacuacion", trend: "sube", stale: true, main: { level_m: 10.55, delta_24h_m: 0.15 }, provenance: [{ data: "h_formosa", source_name: "INA, alturas", observed_at: "2026-12-29T00:00-03:00" }], easy: [{ text: "Prepará hoy un bolso." }],
          technical: [{ key: "evac", value: 8.3 }, { key: "alert", value: 7.8 }, { key: "level", value: 10.55 }] }] };
      const f = (d, valor, series_id = 57) => ({ series_id, timestart: d + "T03:00:00.000Z", valor });
      const pone = (...filas) => { vivo = { at: AHORA, ok: true, filas }; recibir(); return nodo("formosa").main.level_m; };
    """.replace("LIVE", json.dumps(fu.en_vivo()))
    r = subprocess.run(["node", "-e", "(async () => {" + antes + BLOQUE + prueba + "})()"], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_la_altura_nueva_cambia_el_cuadro_y_el_mapa_pero_no_la_curva():
    x = correr("""pone(f("2026-12-29", 10.55), f("2026-12-30", 10.68)); const n = nodo("formosa"), c = E.cities[0];
      console.log(JSON.stringify([n.main, n.trend, n.stale, n.provenance[0].observed_at, medidas(c).length, c.observed.length, c.own.points[0].level_m, deCuando(c)]))""")
    assert x[:7] == [{"level_m": 10.68, "delta_24h_m": 0.13}, "sube", False, "2026-12-30T00:00-03:00", 4, 3, 10.6]
    assert x[7] == "Cuenta hecha con la altura del 29/12 (10,55 m). La del 30/12 (10,68 m) todavía no entró. El río está más alto de lo que esa cuenta esperaba."


@pytest.mark.parametrize("filas", ['f("2026-12-30", 0.32)', 'f("2026-12-30", 99)', 'f("2026-12-30", null)', 'f("2026-12-30", "")', 'f("2026-12-30", "hola")', 'f("2027-01-05", 10.7)', 'f("2026-12-28", 10.2)', 'f("2026-12-29", 10.2)', 'f("2026-12-30", 10.68, 19)', "null", '{ series_id: 57, timestart: "x", valor: 10.6 }'])
def test_lo_que_no_es_creible_no_entra(filas):
    assert correr(f"console.log(JSON.stringify([pone({filas}), deCuando(E.cities[0])]))") == [10.55, ""]


def test_un_valor_absurdo_no_tapa_al_bueno_y_repetir_no_cambia_nada():
    assert correr("""const a = [f("2026-12-30", 10.68), { series_id: 57, timestart: "2026-12-30T12:00:00.000Z", valor: 1.07 }]; console.log(JSON.stringify([pone(...a), pone(...a), E.cities[0].nuevas.length]))""") == [10.68, 10.68, 1]


def test_si_pasa_el_record_se_dice():
    assert correr("""pone(f("2026-12-30", 10.75)); console.log(JSON.stringify([nodo("formosa").status, E.cities[0].record.already]))""") == ["record", True]


def test_hoy_y_ahora_se_cambian_por_la_fecha():
    t, bolso = correr("""pone(f("2026-12-30", 10.68)); console.log(JSON.stringify([E.cities[0].fall.t, nodo("formosa").easy[0].text]))""")
    assert t == "El 8/1 estaría más bajo que el 29/12. Al 29/12 subía unos 15 cm por día. Para los 7 días que siguen al 30/12 se esperan 61 mm."
    assert bolso == "Prepará hoy un bolso."  # un consejo no vence


def test_un_solo_pedido_y_con_espera():
    x = correr("""let n = 0, url = "", falla = false; globalThis.fetch = async (u) => { n++; url = u; if (falla) throw Error("x"); return { ok: true, json: async () => [f("2026-12-29", 10.55)] }; };
      const r = [], pasa = (min) => { const t = Date.now() + min * 6e4; Date.now = () => t; };
      await Promise.all([pedirVivo(), pedirVivo()]); r.push(n); pasa(29); await pedirVivo(); r.push(n); pasa(2); falla = true; await pedirVivo(); r.push(n, vivo.ok, vivo.filas.length); pasa(9); await pedirVivo(); r.push(n); pasa(2); await pedirVivo(); r.push(n);
      document.hidden = true; pasa(60); await pedirVivo(); r.push(n); document.hidden = false; pone(f("2026-12-30", 10.68)); vivo.at = 0; await pedirVivo(); r.push(n, url); console.log(JSON.stringify(r));""")
    assert x[:-1] == [1, 1, 2, False, 1, 2, 3, 3, 3]
    assert "series_id=19,18,17,14,57,55,9&timestart=2026-12-23&timeend=2027-01-01&format=json" in x[-1]


def test_series_y_limites_en_un_solo_lugar():
    v = fu.en_vivo()
    assert set(v["series"]) == {c[2:] for c in fu.INA_ESTACIONES} - {"itaibate"}
    for k, s in v["series"].items():
        assert (s["id"], s["min"], s["max"]) == fu.INA_ESTACIONES["h_" + k][1:] and s["id"]
    assert not re.search(r"series_id=\d|alerta\.ina\.gob\.ar", JS)  # la página no los repite


def test_los_plazos_salen_de_reglas():
    m, v = re.search(r"ATRASO_H = (\d+), REPORTE_H = (\d+)", JS), est.REGLAS["vista"]
    assert [int(x) for x in m.groups()] == [v["atraso_horas"], v["reporte_viejo_horas"]]


def test_las_corridas_no_se_frenan_entre_ellas():
    u, h = ((RAIZ / ".github/workflows" / f).read_text("utf-8") for f in ("update.yml", "historia.yml"))
    grupo = lambda t: re.search(r"concurrency:\n  group: (\w+)", t)[1]  # noqa: E731
    assert grupo(u) != grupo(h) and "cancel-in-progress: ${{ github.event_name == 'workflow_dispatch' }}" in u
    assert all(int(re.search(r"timeout-minutes: (\d+)", t)[1]) <= 60 for t in (u, h))


def test_la_hora_cero_va_solo_donde_esta_comprobada():
    assert {k for k, s in fu.en_vivo()["series"].items() if s["hour_ok"]} == {"corrientes", "itati", "clorinda"}
    assert "sinHora(d) && !E.live?.series?.[p.data.slice(2)]?.hour_ok ?" in JS and not re.search(r"[^\w]hora\((n\.provenance|f\.at|f\.q_out|p\.observed_at)\S*\)(?!\.slice\(0, 5\))", JS)


def test_dato_viejo_es_que_falta_uno_que_ya_tendria_que_estar():
    """Un caudal sale un día después que una altura: a las 63 h es lo último que hay; a las 67 ya falta el siguiente."""
    from datetime import datetime
    T = lambda n: json.loads((RAIZ / "tests" / n).read_text("utf-8"))  # noqa: E731
    ins, cal = T("insumos_prueba.json"), json.loads((RAIZ / "data/calibracion.json").read_text("utf-8"))
    ult = est.m.ultimo(ins["series"]["q_yacyreta_out"])[0]
    for h, viejo in ((63, False), (67, True)):
        e = est.construir(ins, cal, datetime.fromtimestamp(ult.timestamp() + h * 3600, est.m.ART))
        assert next(n for n in e["nodes"] if n["id"] == "yacyreta")["stale"] is viejo
    assert e["headline"]["ttl_flow_h"] == est.REGLAS["caudal_viejo_horas"] == 66


def test_la_tabla_de_el_nino_dice_de_que_dia_es_la_altura():
    """Es la altura de la última cuenta: al lado de una más nueva, "ahora" se contradecía."""
    js = (Path(__file__).resolve().parent.parent / "web" / "app.js").read_text("utf-8")
    assert "(ahora)`" not in js and "${cp.now.year} (al ${dia(" in js
