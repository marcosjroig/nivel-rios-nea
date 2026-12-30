"""Marcas de cada puerto y fuente bien citada (lo encontró el tester comparando con el INA)."""
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / "scripts")]
import estado as est  # noqa: E402
from test_textos import INS, estado, facil  # noqa: E402


def tecnico(e, i):
    return {x["key"]: x for x in next(n for n in e["nodes"] if n["id"] == i)["technical"]}


def test_posadas_tiene_las_marcas_del_ina():
    assert next(n for n in est.NODOS if n[0] == "posadas")[5:] == (11.0, 12.0)
    e = estado()
    assert (tecnico(e, "posadas")["alert"]["value"], tecnico(e, "posadas")["evac"]["value"]) == (11, 12)
    assert "habitual" in facil(e, "posadas") and "marca de evacuación" in facil(e, "posadas")


def test_el_cero_de_la_escala_sale_del_ina(monkeypatch):
    monkeypatch.setitem(INS["meta"], "corrientes", {"alert_m": 6.5, "evac_m": 7, "datum_masl": 42.39})
    assert tecnico(estado(), "corrientes")["datum"]["value"] == 42.39


def test_lo_que_entra_a_yacyreta_cita_a_quien_lo_publica(monkeypatch):
    for fuente in ("eby", "ina_a5"):
        monkeypatch.setitem(INS["series"]["q_yacyreta_in"], "source", fuente)
        x = tecnico(estado(), "yacyreta")["q_in"]
        assert x["source"] == fuente and (fuente == "ina_a5" or "esperaba" in x["note"])
