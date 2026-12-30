"""El pasado, en un solo lugar: datos originales + correcciones aprobadas. Es la ÚNICA forma de leer la historia de alturas y caudales.

Python puro, sin red. Los originales (alturas_historicas.json, caudales_historicos.json) no se tocan nunca.
data/correcciones_datos.json guarda cada corrección una sola vez: serie, fechas, valor viejo y nuevo, motivo, fuente, quién la comprobó y cuándo.
- Solo se aplican las de "status": "aprobada". Las "dudosa" quedan anotadas y no cambian nada.
- Cada día se cambia solo si el original todavía dice el valor viejo. Si alguien vuelve a bajar la serie y ya viene bien, no se corrige dos veces.
- "after": null quiere decir que ese día no hay una lectura que sirva. No se inventa otra.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

D = Path(__file__).resolve().parent.parent / "data"
ARCHIVO = "correcciones_datos.json"


def _leer(n):
    return json.loads((D / n).read_text("utf-8"))


def correcciones(estado=None):
    return [c for c in _leer(ARCHIVO)["corrections"] if estado in (None, c["status"])]


def aplicar(serie, desde, clave, lista):
    """serie: valores diarios desde 'desde' (AAAA-MM-DD). Devuelve otra lista corregida y los días que no coincidían ni con lo viejo ni con lo nuevo."""
    out, raros, ini = list(serie), [], date.fromisoformat(desde)
    igual = lambda a, b: a is b if None in (a, b) else abs(a - b) < .005  # noqa: E731
    for c in lista:
        if c["series"] != clave:
            continue
        i0 = (date.fromisoformat(c["from"]) - ini).days
        for k, (viejo, nuevo) in enumerate(zip(c["before"], c["after"])):
            if not 0 <= (i := i0 + k) < len(out):
                continue
            if igual(serie[i], viejo):
                out[i] = nuevo
            elif not igual(serie[i], nuevo):
                raros.append((ini + timedelta(days=i)).isoformat())
    return out, raros


def alturas(corregidas=True):
    """Lo mismo que alturas_historicas.json, con las correcciones aprobadas puestas. corregidas=False: tal como se bajó."""
    a = _leer("alturas_historicas.json")
    if corregidas:
        c = correcciones("aprobada")
        a["levels"] = {k: aplicar(v, a["from"], "h_" + k, c)[0] for k, v in a["levels"].items()}
        a["yacyreta_m3s"] = aplicar(a["yacyreta_m3s"], a["from"], "q_yacyreta_out", c)[0]
    return a


def caudales(corregidas=True):
    """Lo mismo que caudales_historicos.json, con las correcciones aprobadas puestas."""
    q = _leer("caudales_historicos.json")
    if corregidas:
        c = correcciones("aprobada")
        q["flow"] = {k: aplicar(v, q["from"], "q_" + k, c)[0] for k, v in q["flow"].items()}
    return q
