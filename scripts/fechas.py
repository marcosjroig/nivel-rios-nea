"""¿Qué día habrá bajado? Simula muchos caminos posibles del río y cuenta en cuántos ya cruzó una altura. Python puro.

Cada camino es la cuenta de hoy más un error que esa misma cuenta cometió, de punta a punta, en un día de otro año
(data/fechas.json, scripts/medir_fechas.py). Así cada camino trae la lluvia que nadie esperaba, las segundas subidas y las bajadas lentas
que pasaron de verdad. Cada temporada pesa igual.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

from reglas import REGLAS

MEDIDA = json.loads((Path(__file__).resolve().parent.parent / "data" / "fechas.json").read_text("utf-8"))
R, C = REGLAS["fecha_estimada"], REGLAS["certeza"]
MARGEN = .005  # medio cm: la altura se publica en centímetros


def errores(ciudad, cuenta, grupo):
    """[(peso, error en metros por día desde 0)] de una ciudad. grupo: 'alto' (a menos de un metro de la marca, o más) o 'resto'."""
    ks, out = [0, *MEDIDA["days"]], []
    for e in MEDIDA["rivers"][ciudad][cuenta]["members"][grupo].values():
        for v in e:
            v, d = [0, *v], []
            for (a, x), (b, y) in zip(zip(ks, v), zip(ks[1:], v[1:])):
                d += [(x + (y - x) * k / (b - a)) / 100 for k in range(b - a)]
            out.append((1 / len(e), d + [v[-1] / 100]))
    return out


def chances(camino, d0, nivel, errs):
    """Chance, por día desde hoy, de que el río ya haya estado en 'nivel' o más abajo. Se mira desde el día d0, el punto más alto de la curva."""
    n, d0, cruza, total = min(len(camino) - 1, R["hasta_dia"]), max(d0, 1), {}, 0.0
    for w, e in errs:
        total += w
        d = next((d for d in range(d0, n + 1) if camino[d] + e[d] <= nivel + MARGEN), None)
        if d is not None:
            cruza[d] = cruza.get(d, 0.0) + w
    out, suma = [], 0.0
    for d in range(n + 1):
        suma += cruza.get(d, 0.0)
        out.append(suma / total)
    return out


def llega(ch, p):
    """Primer día en que la chance llega a p, o None."""
    return next((d for d, x in enumerate(ch) if d and x >= p - 1e-9), None)


def estimar(ch, curva, metro=None):
    """(fecha, desde, hasta, corrida) en días desde hoy. curva: día en que la cruza la curva dibujada, o None.
    La fecha es el día en que la chance llega a la mitad, con dos arreglos para que no contradiga a la curva (medido: el error queda igual):
      - si la curva dibujada la cruza, es ese día; si no la cruza, no cae dentro del dibujo;
      - metro: lo que dio esta cuenta para un metro menos. La marca, si está más abajo, nunca va antes, y se corre los mismos días que se corrió el metro."""
    a, z = C["bordes_del_rango"]
    medio, desde, hasta = llega(ch, .5), llega(ch, a), llega(ch, z)
    if medio is None and curva is None:
        return None, None, None, 0
    d = curva if curva is not None else max(medio, REGLAS["horizonte_maximo_dias"] + 1)
    if metro and metro[0]:
        d = max(d, metro[0], medio + metro[3] if curva is None else 0)
    if d >= len(ch):
        return None, None, None, 0
    return d, min(desde or d, d), None if hasta is None else max(hasta, d), d - (medio or d)


def acierto(ciudad, cuenta, grupo, clave, paraguay_alto, nino_fuerte):
    """Cuántas de cada 10 veces la fecha real cayó en el rango: el número más bajo entre todos los años, el Paraguay alto y los El Niño fuertes. Devuelve (de cada 10, en qué grupo, si al fallar casi siempre fue más tarde)."""
    m = MEDIDA["rivers"][ciudad][cuenta]["tested"][grupo][clave]
    if not m["all"] or m["all"]["seasons"] < C["temporadas_minimas"]:
        return None, None, False
    v = [(m[g]["in_range"], g) for g, va, minimo in (("all", True, 1), ("high_paraguay", paraguay_alto, C["temporadas_para_mostrar"]), ("strong_nino", nino_fuerte, R["temporadas_nino_fuerte"])) if va and m.get(g) and m[g]["seasons"] >= minimo]
    p, g = min(v)
    return p // 10, g, m[g]["later"] >= 3 * max(m[g]["earlier"], 1)


def bloque(hoy: date, ch, dias, seguro, sin=None):
    """El campo 'estimate' de la página: {date, from, to, sure}.
      date  día estimado; null si en 120 días la chance no llega a la mitad
      from  principio del rango. Sin date: el último día mirado, para decir "después del …"
      to    final del rango; null si cae más allá del último día mirado
      sure  frase corta: cuánto se cumplió, o por qué no se puede saber"""
    dia = lambda n: (hoy + timedelta(days=n)).isoformat()  # noqa: E731
    d, a, z, _ = dias
    fin = len(ch) - 1
    if d is None:
        n = min(9, int(ch[-1] * 10 + 1e-6))
        antes = sin or f"chance de que pase antes: {f'{n} de cada 10' if n else 'menos de 1 de cada 10'}"
        return {"date": None, "from": dia(fin), "to": None, "sure": antes}
    if sin:
        return {"date": dia(d), "from": dia(a), "to": None if z is None else dia(z), "sure": sin}
    n, g, tarde = seguro
    if n is None:
        s = "sin medir: pasó muy pocas veces para saber cuánto acierta"
    else:
        s = f"rangos así acertaron {n or 'menos de 1'} de cada 10 veces" + {"all": "", "high_paraguay": " con el Paraguay alto", "strong_nino": " en los El Niño fuertes"}[g]
        s = ("poco segura: " if n < REGLAS["frase"]["segura_desde"] else "") + s
        s += ", y cuando falló casi siempre bajó más tarde" if tarde and n < REGLAS["frase"]["segura_desde"] else ""
    return {"date": dia(d), "from": dia(a), "to": None if z is None else dia(z), "sure": s}
