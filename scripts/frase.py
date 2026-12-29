"""La frase más útil de cada ciudad que se cumplió 8 de cada 10 veces o más. Se lee data/frase.json (scripts/medir_frase.py).

Son dos tipos y siempre se miran en este orden:
  1. "Seguiría sobre la marca de evacuación por lo menos hasta el día tal", si son 7 días o más y se cumplió bastante.
  2. "En 7 días estaría entre X e Y".
Si ninguna llega a 8 de cada 10, va la que más se cumplió, con su acierto real, y se dice que es poco segura.
"""
from __future__ import annotations

import json
import math
from datetime import date, timedelta
from pathlib import Path

from reglas import REGLAS

MEDIDA = json.loads((Path(__file__).resolve().parent.parent / "data" / "frase.json").read_text("utf-8"))["rivers"]
F, R = REGLAS["frase"], REGLAS["certeza"]
MES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def num(v):
    return f"{v:.1f}".replace(".", ",")


def acierto(x, dias):
    """De cada 10, para abajo."""
    lejos = x["tested_14_days_or_more"]
    v = [x["pct"]] + ([lejos["pct"]] if dias >= 14 and lejos and lejos["seasons"] >= R["temporadas_para_mostrar"] else [])
    return None if None in v else min(v) // 10


def elegir(hoy: date, h0, evac, puntos, baja, x):
    """x: lo medido para la cuenta de esta ciudad, o None si la ciudad copia o es un lago. baja: el bloque below_evac de la bajada, o None."""
    dia = lambda n: (lambda d: f"{d.day} de {MES[d.month - 1]}")(hoy + timedelta(days=n))  # noqa: E731
    sigue = None
    if x and x["max_days"] and baja and evac and h0 >= evac:
        n = (date.fromisoformat(baja["early"]) - hoy).days - 1 if baja["early"] else REGLAS["horizonte_maximo_dias"]
        n = min(n, x["max_days"])
        d = acierto(x, n)
        if n >= F["dias_minimos"] and d is not None:
            como = f"Frases como esta se cumplieron {d} de cada 10 veces" if d >= F["segura_desde"] else f"Es poco segura: se cumplió {d or 'menos de 1'} de cada 10 veces"
            sigue = {"kind": "sigue_sobre_la_marca", "text": f"Seguiría sobre la marca de evacuación por lo menos hasta el {dia(n)}.", "of_10": d, "until": (hoy + timedelta(days=n)).isoformat(), "sure": como + ("." if x["seasons"] >= R["temporadas_para_mostrar"] else f", pero se probó en solo {x['seasons']} temporadas.")}
            if d >= F["segura_desde"]:
                return sigue
    p = puntos[F["alturas_a_dias"] - 1]
    a, z, d = math.floor(p["low_m"] * 10 + 1e-6) / 10, math.ceil(p["high_m"] * 10 - 1e-6) / 10, None if p["pct"] is None else p["pct"] // 10
    if sigue and d is not None and sigue["of_10"] > d:
        return sigue
    texto = f"El {dia(F['alturas_a_dias'])} estaría entre {num(a)} y {num(z)} m."
    como = "No pudimos medir cuánto acierta." if d is None else f"Acertó {d} de cada 10 veces." if d >= F["segura_desde"] else f"Es poco segura: acertó {d or 'menos de 1'} de cada 10 veces."
    return {"kind": "altura_a_7_dias", "text": texto, "of_10": d, "until": p["date"], "sure": como}
