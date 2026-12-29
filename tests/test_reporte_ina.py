"""El reporte diario del INA se lee solo y se pasa a palabras simples sin inventar."""
import copy
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import fetch_and_balance as fb  # noqa: E402
import fuentes as fu  # noqa: E402
import reporte_ina as R  # noqa: E402
from estado import construir  # noqa: E402

REAL = (RAIZ / "tests/reporte_ina.html").read_text("utf-8")
CAL = json.loads((RAIZ / "data/calibracion.json").read_text("utf-8"))
INS = json.loads((RAIZ / "tests/insumos_prueba.json").read_text("utf-8"))


def pagina(*ps, fecha="28/12/2026"):
    return f"<div>Fecha de actualización: <b>{fecha}</b></div>" + "".join(f"<div>- {p}</div>" for p in ps)


def cor(futuro):
    return R.leer(pagina("El río Paraná en Corrientes - Goya se observa en ascenso por tránsito de onda. " + futuro))


def test_el_reporte_real_dice_lo_mismo_que_se_habia_escrito_a_mano():
    r = R.leer(REAL)
    c = r["cities"]
    assert r["at"].startswith("2026-12-28") and set(c) == {"corrientes", "paso_patria", "itati", "posadas", "formosa", "clorinda"}
    assert "suba apenas durante 3 a 7 días, y que después baje de a poco" in c["corrientes"]
    assert "siga sobre el nivel de evacuación durante los primeros diez días de enero" in c["corrientes"]
    assert "menos agua durante unos 4 días" in c["itati"] and "a Yacyretá entre menos agua" in c["posadas"] and "repunte" in c["posadas"]
    assert "siga subiendo durante unos 7 días, cada vez más despacio" in c["formosa"] and "récord" in c["formosa"]
    assert "Puerto Pilcomayo" in c["clorinda"] and "récord" not in c["clorinda"]
    assert r["peak"] == {"corrientes": "2027-01-04", "formosa": "2027-01-04"}


@pytest.mark.parametrize("futuro,dice", [
    ("Durante los próximos 5 días se prevé que continúe en descenso en aguas altas.", "siga bajando durante unos 5 días"),
    ("Durante los próximos 3 días se prevé ascenso en aguas altas.", "suba durante unos 3 días"),
    ("A corto plazo se espera que permanezca estable en aguas medias.", "se mantenga estable en los próximos días"),
])
def test_cambia_con_lo_que_dice_el_ina(futuro, dice):
    r = cor(futuro)
    assert dice in r["cities"]["corrientes"] and r["peak"] == {}


@pytest.mark.parametrize("futuro", [
    "Durante los próximos 5 días no se espera descenso.",
    "Durante los próximos 5 días se prevé ascenso con posterior descenso.",
    "Se espera un comportamiento complejo durante los próximos días.",
    "Durante los próximos 5 días se prevé descenso, con baja probabilidad de sostener la excedencia del nivel de Evacuación.",
])
def test_lo_que_no_se_entiende_se_cita_y_no_se_interpreta(futuro):
    r = cor(futuro)
    assert r["cities"]["corrientes"] == f"El INA dice: «{futuro}»" and r["peak"] == {}


def test_lo_que_pasa_aguas_abajo_no_se_cuenta_en_corrientes():
    r = cor("Durante los próximos 5 días se prevé descenso. Por otro lado, en Goya se prevé franco ascenso durante los próximos 9 días.")
    assert "baje" in r["cities"]["corrientes"] and "9 días" not in r["cities"]["corrientes"]


def test_falta_un_parrafo_o_cambia_la_pagina():
    assert set(cor("Durante los próximos 5 días se prevé descenso.")["cities"]) == {"corrientes"}
    for mala in ("<html>mantenimiento</html>", pagina(), pagina("El río Uruguay en San Javier se observa con leves oscilaciones y se prevé que suba.")):
        with pytest.raises(ValueError):
            R.leer(mala)


def _corrida(monkeypatch, respuesta):
    """Una actualización completa con la red cortada, salvo el reporte."""
    def bajar(url, *a, **k):
        if url == fu.REPORTE and respuesta is not None:
            return respuesta.encode()
        raise RuntimeError("sin red")
    monkeypatch.setattr(fu, "bajar", bajar)
    ins = copy.deepcopy(INS)
    reg = fb.actualizar(ins, CAL, datetime.fromisoformat("2027-01-02T07:00:00-03:00"))
    return ins, next(x for x in reg if x["name"] == "INA reporte")


def test_se_baja_solo_y_si_falla_queda_el_ultimo(monkeypatch):
    nuevo = pagina("El río Paraná en Corrientes - Goya se observa en descenso. Durante los próximos 6 días se prevé que continúe en descenso.", fecha="02/01/2027")
    ins, reg = _corrida(monkeypatch, nuevo)
    assert reg["ok"] and reg["last"] == "2027-01-02" and "siga bajando durante unos 6 días" in ins["outlook_ina"]["cities"]["corrientes"]
    ins, reg = _corrida(monkeypatch, None)
    assert not reg["ok"] and not reg["used"] and ins["outlook_ina"] == INS["outlook_ina"]


def test_un_reporte_viejo_no_desaparece_en_silencio():
    f = lambda t: {c["id"]: c["outlook"] for c in construir(copy.deepcopy(INS), CAL, datetime.fromisoformat(t))["cities"]}  # noqa: E731
    assert "El INA espera" in f("2026-12-29T07:00:00-03:00")["corrientes"]["text"]
    v = f("2027-01-05T07:00:00-03:00")["corrientes"]
    assert "No tenemos un reporte nuevo" in v["text"] and v["at"].startswith("2026-12-28")


DMH = '<h3>Localidad: Asunción</h3><td class="text-center"><span>29-12-2026</span></td><td class="text-center"><span>9.29m</span></td><td><span>28-12-2026</span></td><td><span>9.23m</span></td><td><span>27-12-2026</span></td><td><span>99.0m</span></td>'


def test_asuncion_sale_de_la_fuente_oficial_de_paraguay():
    assert fu.parse_dmh(DMH, "Asunción", -3, 13) == {"2026-12-29": 9.29, "2026-12-28": 9.23}  # 99 m es imposible
    for mala in (DMH.replace("Localidad: Asunción", "Localidad: Pilar"), "<h3>Localidad: Asunción</h3>", "<html>error</html>"):
        with pytest.raises(ValueError):
            fu.parse_dmh(mala, "Asunción", -3, 13)


def test_ningun_dato_de_la_pagina_se_carga_a_mano():
    """Regla del dueño (29/12/2026): todo lo que cambia se busca solo cada 3 horas."""
    fu_itaipu = {"q_itaipu_out", "q_itaipu_in", "q_itaipu_turb", "q_itaipu_spill"}  # fuentes.ons_itaipu
    solas = set(fu.INA_DIARIAS) | set(fu.INA_ESTACIONES) | {"h_asuncion", *fu_itaipu, "q_yacyreta_spill", "h_lago_yacyreta", *fu.ONS_POSTOS.values()}
    assert {k for k in INS["series"] if not k.startswith("q_af_")} <= solas
    assert {s["source"] for s in INS["series"].values()} <= {"ina_a5", "ons", "dmh", "eby", "ana"}
