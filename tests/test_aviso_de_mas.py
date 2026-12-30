"""El aviso "esta cuenta puede decir de más": sale solo si se cumplen las dos cosas y se va solo."""
import copy
import json
import sys
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import cuenca as cu  # noqa: E402

INS = json.loads((RAIZ / "tests/insumos_cuenta.json").read_text("utf-8"))
HOY = date(2026, 12, 29)


def cuenca(concepcion):
    ins = copy.deepcopy(INS)
    if concepcion is None:
        ins["series"].pop("h_concepcion", None)
    else:
        dias = [f"2026-12-{d}" for d in range(10, 30)]
        ins["series"]["h_concepcion"] = {"unit": "m", "source": "dmh", "url": "", "captured_at": "2026-12-29", "points": [[d, concepcion(k)] for k, d in enumerate(dias)]}
    return cu.Cuenca(ins, ins["series"], HOY)


BAJA, SUBE = (lambda k: 9.0 + min(k, 15) * .05 - max(0, k - 15) * .06), (lambda k: 9.0 + k * .05)


def test_las_dos_condiciones(monkeypatch):
    for repaso, forma, sale in (([53, 67, 55], BAJA, True), ([53, 67, 55], SUBE, False), ([53, 67, 55], None, False), ([5, 10, 8], BAJA, False), ([60, 40, -3], BAJA, False), (None, BAJA, False)):
        c = cuenca(forma)
        monkeypatch.setattr(c, "repaso", lambda ciudad, r=repaso: r)
        assert bool(c.aviso_de_mas("clorinda")) is sale, (repaso, sale)
    monkeypatch.setattr(c, "repaso", lambda ciudad: [50, 50, 50])
    assert c.aviso_de_mas("corrientes") is None  # Concepción no dice nada del Paraná


def test_un_dato_viejo_de_concepcion_no_cuenta():
    c = cuenca(BAJA)
    c.hoy = date(2027, 1, 3)
    assert not c.baja_de_verdad("concepcion")


def test_repasar_no_cambia_la_cuenta_de_hoy():
    c = cuenca(BAJA)
    antes = c.sendas("clorinda")
    c.repaso("clorinda")
    assert c.sendas("clorinda") == antes


def test_en_celular_se_ve():
    html, css, js = ((RAIZ / "web" / f).read_text("utf-8") for f in ("index.html", "estilo.css", "app.js"))
    assert html.index('id="ojo"') < html.index('id="hitos"') and '$("ojo").textContent = !confiable ? `Ojo: ${pb.number_text' in js and ": f.fall?.over?.text ||" in js and js.count('$("ojo")') == 1 and ".movil #ojo" not in css
