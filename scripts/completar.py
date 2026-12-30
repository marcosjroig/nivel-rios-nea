"""Un puerto no publicó su última lectura: ¿cuánto mediría? Se deduce con lo que cambiaron los puertos vecinos desde su último dato.

Python puro, sin red. Los números salen de data/completar.json, que escribe scripts/medir_calidad.py. Medición en docs/METODO.md, "Calidad de los datos".
- Solo para el final de la serie, y hasta los días que se midió que no erra más de 'max_margin_cm'. Los huecos del medio se unen con una recta (lluvia.rellenar).
- Se usan solo lecturas medidas, nunca otra deducida. Si el vecino tampoco publicó, no se deduce.
- Lo deducido lleva siempre su margen: 8 de cada 10 veces erró eso o menos.
- Los caudales de las represas se deducen en contraprueba.py: acá, solo alturas.
"""
from __future__ import annotations

import json
from datetime import timedelta
from functools import lru_cache
from pathlib import Path

ARCHIVO = Path(__file__).resolve().parent.parent / "data" / "completar.json"


@lru_cache(1)
def configuracion():
    return json.loads(ARCHIVO.read_text("utf-8"))["ports"]


def deducir(alturas, puerto, dia, conf=None):
    """alturas: {puerto: {día: metros}}, solo lo medido. Devuelve {'value', 'margin_cm', 'days', 'with'} para 'dia', o None si no alcanza o si hay lectura."""
    propio = alturas.get(puerto) or {}
    if propio.get(dia) is not None:
        return None
    for op in (conf or configuracion()).get(puerto, []):
        g = next((k for k in range(1, max(map(int, op["days"])) + 1) if propio.get(dia - timedelta(days=k)) is not None), None)
        c = op["days"].get(str(g))
        if not c:
            continue
        u = dia - timedelta(days=g)
        pares = [(alturas.get(v) or {}, dia, u) for v in op["with"]] + [(propio, u, u - timedelta(days=k)) for k in (1, 3)]
        x = [(s.get(a), s.get(b)) for s, a, b in pares]
        if any(None in p for p in x):
            continue
        v = propio[u] + c["intercept"] + sum(w * (a - b) for w, (a, b) in zip(c["coef"], x))
        return {"value": round(v, 2), "margin_cm": c["margin_cm"], "days": g, "with": op["with"]}
    return None
