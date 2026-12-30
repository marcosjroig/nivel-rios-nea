"""El pasado, en un solo lugar: datos originales + días que se suman solos + correcciones aprobadas. Es la ÚNICA forma de leer la historia de alturas, caudales y lluvia.

Python puro, sin red. Los originales (alturas_historicas.json, caudales_historicos.json, lluvia_historica.json) no se tocan nunca.
data/pasado_diario.json (scripts/sumar_dias.py) trae los días posteriores. Solo llena días vacíos: si el original ya tiene un valor, vale el original.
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
ARCHIVO, DIARIO = "correcciones_datos.json", "pasado_diario.json"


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


def diario():
    return _leer(DIARIO) if (D / DIARIO).exists() else {}


def completar(tabla, desde, prefijo, dias):
    """tabla: {nombre: valores diarios}. Agrega los días sumados y deja todas las series igual de largas. Un día sin dato queda vacío: nada se corre de lugar."""
    ini = date.fromisoformat(desde)
    pos = {(date.fromisoformat(d) - ini).days: v for d, v in dias.items()}
    largo = max([len(v) for v in tabla.values()] + [i + 1 for i, v in pos.items() if any(prefijo + k in v for k in tabla)])
    out = {k: list(v) + [None] * (largo - len(v)) for k, v in tabla.items()}
    for i, v in pos.items():
        for k, s in out.items():
            if 0 <= i < largo and s[i] is None:
                s[i] = v.get(prefijo + k)
    return out


def alturas(corregidas=True):
    """Lo mismo que alturas_historicas.json, con los días sumados y las correcciones aprobadas puestas. corregidas=False: tal como se bajó."""
    a = _leer("alturas_historicas.json")
    if corregidas:
        t = completar({**{"h_" + k: v for k, v in a["levels"].items()}, "q_yacyreta_out": a["yacyreta_m3s"]}, a["from"], "", diario().get("days", {}))
        a["yacyreta_m3s"], a["levels"] = t.pop("q_yacyreta_out"), {k[2:]: v for k, v in t.items()}
        c = correcciones("aprobada")
        a["levels"] = {k: aplicar(v, a["from"], "h_" + k, c)[0] for k, v in a["levels"].items()}
        a["yacyreta_m3s"] = aplicar(a["yacyreta_m3s"], a["from"], "q_yacyreta_out", c)[0]
    return a


def caudales(corregidas=True):
    """Lo mismo que caudales_historicos.json, con los días sumados y las correcciones aprobadas puestas."""
    q = _leer("caudales_historicos.json")
    if corregidas:
        q["flow"] = completar(q["flow"], q["from"], "q_", diario().get("days", {}))
        c = correcciones("aprobada")
        q["flow"] = {k: aplicar(v, q["from"], "q_" + k, c)[0] for k, v in q["flow"].items()}
    return q


def lluvia(corregidas=True):
    """Lo mismo que lluvia_historica.json, con los días sumados. mm por día y por afluente."""
    ll = _leer("lluvia_historica.json")
    if corregidas:
        ll["rain"] = completar(ll["rain"], ll["from"], "r_", diario().get("days", {}))
        ll["rain"] = {k: aplicar(v, ll["from"], "r_" + k, correcciones("aprobada"))[0] for k, v in ll["rain"].items()}
    return ll
