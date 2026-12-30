"""El pasado se completa solo: suma los días que faltan, sin pisar nada y sin cambiar el pronóstico."""
import json
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
import pasado  # noqa: E402
import sumar_dias as sd  # noqa: E402

AHORA = datetime.fromisoformat("2026-01-20T12:00-03:00")
D = [(date(2026, 1, 1) + timedelta(days=i)).isoformat() for i in range(20)]  # hasta el 20/1, que es "hoy"


def ins(alt=None, lluvia=None, caudal=None, fuente="ina_a5"):
    alt = alt or {d: 8 + i / 10 for i, d in enumerate(D)}
    caudal = caudal or {d: 20000 + 100 * i for i, d in enumerate(D)}
    return {"series": {"h_corrientes": {"source": fuente, "points": [list(x) for x in alt.items()]}, "q_itaipu_out": {"source": "ons", "points": [list(x) for x in caudal.items()]}},
            "lluvia_afluentes": {"medida": {"iguazu": lluvia or {d: 5.0 for d in D}}}}


BASE = {"h_corrientes": (D[0], [8.0, 8.1, 8.2, None, 8.4]), "q_itaipu": (D[0], [20000, 20100, 20200, 20300, 20400]), "r_iguazu": (D[0], [5.0] * 5)}


def col(x, k):
    return {d: v[k] for d, v in x["days"].items() if k in v}


def test_completa_los_salteados_y_el_hueco_y_hoy_no_entra():
    x = sd.sumar({}, ins(), BASE, AHORA)
    assert list(col(x, "h_corrientes")) == [D[3], *D[5:19]] and col(x, "h_corrientes")[D[3]] == 8.3
    assert list(col(x, "q_itaipu")) == D[5:19] and list(col(x, "r_iguazu")) == D[5:19]
    assert not x["doubtful"] and not x["revised"]


def test_repetir_da_lo_mismo_letra_por_letra():
    x = sd.sumar({}, ins(), BASE, AHORA)
    assert sd.texto(sd.sumar(json.loads(sd.texto(x)), ins(), BASE, AHORA)) == sd.texto(x)


def test_lo_sumado_sigue_a_la_fuente_hasta_que_queda_firme_y_el_original_nunca_cambia():
    x = sd.sumar({}, ins(), BASE, AHORA)
    otro = ins(alt={d: 8 + i / 10 + (0.3 if d in (D[1], D[8]) else 0) for i, d in enumerate(D)})
    y = sd.sumar(x, otro, BASE, AHORA)
    assert round(y["days"][D[8]]["h_corrientes"], 2) == 9.1 and {k: v for k, v in y["days"].items() if k != D[8]} == {k: v for k, v in x["days"].items() if k != D[8]}
    assert [(r["date"], round(r["was"], 2), round(r["now"], 2), r["applied"]) for r in y["revised"]] == [(D[1], 8.1, 8.4, False), (D[8], 8.8, 9.1, True)]
    assert sd.sumar(y, otro, BASE, AHORA) == y
    tarde = sd.sumar(x, otro, BASE, AHORA + timedelta(days=10))
    assert tarde["days"][D[8]] == x["days"][D[8]] and not any(r["applied"] for r in tarde["revised"])


def test_un_dia_sin_dato_queda_vacio_y_se_completa_despues():
    alt = {d: 8 + i / 10 for i, d in enumerate(D)}
    x = sd.sumar({}, ins(alt={d: v for d, v in alt.items() if d != D[10]}), BASE, AHORA)
    assert D[10] not in col(x, "h_corrientes") and col(x, "h_corrientes")[D[11]] == alt[D[11]]
    assert col(sd.sumar(x, ins(), BASE, AHORA), "h_corrientes")[D[10]] == alt[D[10]]


@pytest.mark.parametrize("v,motivo", [(0.32, "salto"), (10.5, "salto"), (99, "fuera de rango"), (None, "fuera de rango")])
def test_lo_dudoso_queda_marcado_y_no_entra(v, motivo):
    x = sd.sumar({}, ins(alt={d: v if d == D[18] else 8 + i / 10 for i, d in enumerate(D)}), BASE, AHORA)
    assert D[18] not in col(x, "h_corrientes") and D[17] in col(x, "h_corrientes")
    assert [(r["series"], r["date"], r["reason"]) for r in x["doubtful"]] == [("h_corrientes", D[18], motivo)]


def test_si_los_dias_siguientes_lo_confirman_entra():
    q = {d: 12000 if i < 17 else 30000 for i, d in enumerate(D)}
    base = {"q_itaipu": (D[0], [12000] * 17)}
    antes = sd.sumar({}, ins(caudal=q), base, datetime.fromisoformat("2026-01-19T00:01-03:00"))
    assert antes["doubtful"][0]["date"] == D[17] and not antes["days"].get(D[17], {}).get("q_itaipu")
    q |= {(date(2026, 1, 20) + timedelta(days=i)).isoformat(): 30000 for i in range(3)}
    despues = sd.sumar(antes, ins(caudal=q), base, datetime.fromisoformat("2026-01-23T12:00-03:00"))
    assert not despues["doubtful"] and despues["days"][D[17]]["q_itaipu"] == 30000


def test_quieto_copia_y_vecinos():
    def con(**puertos):
        x = ins()
        x["series"] |= {"h_" + k: {"source": "dmh" if k in ("asuncion", "rosario") else "ina_a5", "points": [[d, v[i]] for i, d in enumerate(D)]} for k, v in puertos.items()}
        return {(r["series"], r["reason"]) for r in sd.sumar({}, x, {"h_" + k: (D[0], v[:15]) for k, v in puertos.items()}, AHORA)["doubtful"]}
    sube = [7 + i / 10 for i in range(20)]
    assert ("h_asuncion", "quieto mientras un vecino se mueve") in con(clorinda=sube, asuncion=sube[:14] + [8.3] * 6)
    assert ("h_clorinda", "copia de un vecino") in con(clorinda=sube, asuncion=[x + .4 for x in sube])
    junto = {"corrientes": sube, "paso_patria": [x + .5 + i % 3 / 50 for i, x in enumerate(sube)], "itati": [x + .7 + i % 4 / 50 for i, x in enumerate(sube)]}
    assert not con(**junto)
    assert ("h_corrientes", "no coincide con los vecinos") in con(**{**junto, "corrientes": sube[:18] + [sube[18] + .45, 9]})


def test_el_dia_termina_a_la_medianoche_de_argentina():
    ultimo = lambda h: max(col(sd.sumar({}, ins(), BASE, datetime.fromisoformat(h)), "h_corrientes"))  # noqa: E731
    assert ultimo("2026-01-19T23:59-03:00") == D[17] == ultimo("2026-01-20T02:59+00:00")
    assert ultimo("2026-01-20T00:01-03:00") == D[18]


def test_una_fuente_de_respaldo_o_una_lectura_con_hora_no_entran():
    assert not col(sd.sumar({}, ins(fuente="dmh"), BASE, AHORA), "h_corrientes")
    assert not col(sd.sumar({}, ins(alt={d + "T09:00-03:00": 8.0 for d in D}), BASE, AHORA), "h_corrientes")


def test_pasado_une_sin_pisar_ni_correr_dias(monkeypatch, tmp_path):
    for n, x in {"alturas_historicas.json": {"from": D[0], "levels": {"a": [1.0, None, 3.0], "b": [4.0, 5.0, 6.0]}, "yacyreta_m3s": [7, 8, 9]}, "lluvia_historica.json": {"from": D[0], "rain": {"i": [1.0]}}, "caudales_historicos.json": {"from": D[0], "flow": {"z": [1]}},
                 "correcciones_datos.json": {"corrections": [{"series": "h_b", "status": "aprobada", "from": D[4], "before": [9.0], "after": [None]}]},
                 "pasado_diario.json": {"days": {D[0]: {"h_a": 50.0}, D[1]: {"h_a": 2.0}, D[4]: {"h_a": 5.0, "h_b": 9.0}, D[2]: {"r_i": 0.0}}}}.items():
        (tmp_path / n).write_text(json.dumps(x), "utf-8")
    monkeypatch.setattr(pasado, "D", tmp_path)
    a = pasado.alturas()
    assert a["levels"] == {"a": [1.0, 2.0, 3.0, None, 5.0], "b": [4.0, 5.0, 6.0, None, None]} and a["yacyreta_m3s"] == [7, 8, 9, None, None]
    assert pasado.lluvia()["rain"]["i"] == [1.0, None, 0.0] and pasado.caudales()["flow"]["z"] == [1]
    assert pasado.alturas(False)["levels"]["a"] == [1.0, None, 3.0]  # la cuenta de cada día lee esto


def test_todas_las_series_de_la_historia_se_completan():
    a, q, ll = pasado.alturas(False), pasado.caudales(False), pasado.lluvia(False)
    assert set(sd.series()) == {f"h_{k}" for k in a["levels"]} | {"q_yacyreta_out"} | {f"q_{k}" for k in q["flow"]}
    assert set(ll["rain"]) == {s["id"] for r in json.loads((RAIZ / "data/subcuencas.json").read_text("utf-8"))["rios"].values() for s in r}


def test_va_dentro_de_la_actualizacion_y_si_falla_no_la_frena():
    t = (RAIZ / ".github/workflows/update.yml").read_text("utf-8")
    paso = t[t.index("python scripts/sumar_dias.py"):t.index("- name: Guardar solo si cambió algo")]
    assert t.index("fetch_and_balance.py") < t.index("sumar_dias.py") and "continue-on-error: true" in paso


def test_la_cuenta_de_cada_dia_no_lee_los_dias_sumados():
    for n in ("cuenca.py", "estado.py", "razones.py"):
        for x in re.findall(r"pasado\.(?:alturas|caudales|lluvia)\((.*?)\)", (RAIZ / "scripts" / n).read_text("utf-8")):
            assert x.startswith('REGLAS["historia_corregida"'), n


def test_los_originales_no_se_vuelven_a_bajar_solos():
    t = (RAIZ / ".github/workflows/historia.yml").read_text("utf-8")
    assert "bajar_historia.py --solo-oni\n        if: ${{ !inputs.todo }}" in t and "bajar_caudales.py\n        if: ${{ inputs.todo }}" in t


def test_cada_serie_tiene_su_limite():
    con = {k[2:] for k in sd.series() if k[0] == "h"}, {k[2:] for k in sd.series() if k[0] == "q"} - {"grande"}
    assert (set(sd.C["salto_dia_m"]), set(sd.C["caudal_veces"])) == con and set(sd.C["contra_vecinos_m"]) == set(sd.C["vecinos"])
