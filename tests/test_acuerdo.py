"""Las dos cuentas: se dice "más bajo que hoy" solo si coinciden, y lo poco seguro no se escribe."""
import copy
import json
import sys
from datetime import date
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import acuerdo  # noqa: E402
import textos  # noqa: E402

HOY = date(2026, 12, 29)
DIAS = [f"2026-12-{d}" for d in range(10, 29)]
serie = lambda f: {"points": [[d, f(k)] for k, d in enumerate(DIAS)]}  # noqa: E731
MENOS = {"q_itaipu_out": serie(lambda k: 30000 - 200 * k), "q_af_iguazu": serie(lambda k: 3000)}
MAS = {**MENOS, "q_itaipu_out": serie(lambda k: 20000 + 200 * k)}
BAJA, SUBE = [8.3 - .05 * k for k in range(31)], [8.3 + .05 * k for k in range(31)]


def test_solo_si_las_dos_coinciden():
    assert acuerdo.bloque("corrientes", MENOS, HOY, 8.3, BAJA)["of_10"] in (8, 9)
    for S, camino in ((MAS, BAJA), (MENOS, SUBE), (MAS, SUBE), ({}, BAJA)):
        assert acuerdo.bloque("corrientes", S, HOY, 8.3, camino) is None
    assert acuerdo.bloque("clorinda", MENOS, HOY, 9.6, BAJA) is None  # esa agua no le llega
    assert acuerdo.bloque("corrientes", MENOS, HOY, 4.0, BAJA) is None  # no se probó con el río bajo


def test_un_caudal_viejo_no_cuenta():
    assert acuerdo.bloque("corrientes", MENOS, date(2027, 1, 3), 8.3, BAJA) is None


def test_sin_acierto_suficiente_no_se_dice(monkeypatch, tmp_path):
    d = json.loads(acuerdo.ARCHIVO.read_text("utf-8"))
    d["rivers"]["corrientes"]["this_flood"]["pct"] = 70
    (tmp_path / "a.json").write_text(json.dumps(d), "utf-8")
    monkeypatch.setattr(acuerdo, "ARCHIVO", tmp_path / "a.json")
    assert acuerdo.bloque("corrientes", MENOS, HOY, 8.3, BAJA) is None


@pytest.mark.parametrize("sure,va", [("acertó 8 de cada 10", True), ("acertó 9 de cada 10", True), ("poco segura: acertó 6 de cada 10", False), ("no hay con qué comprobarla", False)])
def test_una_fecha_poco_segura_no_se_escribe(sure, va):
    k = {"estimate": {"date": "2027-01-14", "from": "2027-01-10", "to": "2027-02-22", "sure": sure}, "when": "quizas", "chance": 7}
    assert bool(textos.plazo(copy.deepcopy(k), True)) is va
