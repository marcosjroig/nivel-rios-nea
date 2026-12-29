import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import motor as m  # noqa: E402

CAL = json.loads((RAIZ / "data/calibracion.json").read_text("utf-8"))
CURVA = m.CurvaHQ(CAL["hq_corrientes"]["table"])


def serie(*vals, desde="2026-01-01"):
    d = datetime.fromisoformat(desde)
    return {"points": [[(d + timedelta(days=i)).date().isoformat(), v] for i, v in enumerate(vals)]}


def test_embalse_conserva_agua():
    b = m.balance_embalse(q_in=30000, q_turb=10000, q_spill=18000)
    assert b["q_out"] == 28000 and b["dv_dt"] == 2000  # entra más de lo que sale: el lago sube
    assert m.balance_embalse(q_out=28000, q_spill=18000)["q_turb"] == 10000
    assert m.balance_embalse(q_out=28000)["dv_dt"] is None


def test_residuo_corre_cada_entrada_por_su_viaje():
    # Paraná: escalón de 1.000 que tarda 3 días. Paraguay sin cambios.
    parana, paraguay = serie(100, 100, 1100, 1100, 1100, 1100), serie(*[50] * 6)
    corrientes = serie(150, 150, 150, 150, 150, 1150)
    r = m.residuo(corrientes, [("Paraná", parana, 72), ("Paraguay", paraguay, 0)], 200)
    assert r["residual_m3s"] == 0 and r["uncertainty_m3s"] == 200
    assert [x["lag_h"] for x in r["inputs_used"]] == [72, 0]


def test_residuo_atribuye_lo_no_medido():
    """El ejemplo del pedido: si el Paraguay no cambió y falta medir el Iguazú, el resto es suyo."""
    r = m.residuo(serie(3000, 3700), [("Paraguay", serie(3000, 3000), 0)], 100)
    assert r["residual_m3s"] == 700


def test_residuo_no_inventa_si_falta_un_sensor():
    r = m.residuo(serie(100, 100), [("Iguazú", {"points": []}, 0)], 10)
    assert r["residual_m3s"] is None and r["missing_sensors"] == ["Iguazú"]


def test_curva_hq_ida_y_vuelta_y_mas_plana_arriba():
    for h in (2.5, 5.0, 7.2, 8.27, 8.8):
        assert CURVA.altura(CURVA.caudal(h)) == pytest.approx(h, abs=1e-6)
    assert CURVA.cm_por_1000(3.0) > CURVA.cm_por_1000(8.0) > 0
    assert CURVA.en_rango(8.0) and not CURVA.en_rango(8.8)


def test_delta_usa_la_misma_escala_y_no_adivina():
    s = serie(8.0, 8.1, 8.27)
    assert m.delta(s, 24) == 0.17
    assert m.delta(s, 72) is None


def test_lluvia_mas_agua_y_suelo_mojado_suben_mas():
    reg = CAL["rain"]["regions"][1]
    seco, mojado = (m.impacto_lluvia(50, api, reg, CURVA, 6.0) for api in (10, 200))
    assert mojado["dq_m3s"][1] > seco["dq_m3s"][1]
    assert m.impacto_lluvia(0, 0, reg, CURVA, 6.0)["dh_cm"] == [0, 0]
    # nunca puede salir más agua que la que llovió
    assert mojado["dq_m3s"][1] * reg["base_days"] * 86400 <= 50 * reg["area_km2"] * 1000


def test_indice_antecedente_olvida():
    assert m.indice_antecedente([100, 0, 0]) == pytest.approx(81)


@pytest.mark.parametrize("nivel,esperado", [(6.49, "normal"), (6.5, "alerta"), (7.0, "evacuacion"), (None, "sin_dato")])
def test_estado_cauce(nivel, esperado):
    assert m.estado_cauce(nivel, 6.5, 7.0) == esperado


def test_desagues_van_aparte_del_cauce():
    assert m.estado_desagues(7.95, 7.92) == "reflujo"
    assert m.estado_desagues(7.95, 7.92, 80) == "reflujo_con_lluvia"
    assert m.estado_desagues(7.70, 7.92) == "atencion"
    assert m.estado_desagues(7.0, 7.92) == "normal" and m.estado_cauce(7.0, 6.5, 7.0) == "evacuacion"


def test_estimacion_sin_cambios_queda_igual_y_avisa_si_falta():
    s = {k: serie(*[v] * 10) for k, v in dict(h_corrientes=6.0, q_yacyreta_out=2e4, q_itaipu_out=1e4, q_andresito=1e3, h_formosa=5).items()}
    r = m.estimar_7_dias(s, CAL, CURVA)
    assert {p["level_m"] for p in r["points"]} == {6.0} and r["points"][0]["phase"] == "meseta"
    del s["q_andresito"]
    r = m.estimar_7_dias(s, CAL, CURVA)
    assert r["points"] == [] and r["missing"] == ["q_andresito"]
