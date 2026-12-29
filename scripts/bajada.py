"""¿Cuándo baja? Proyecta la crecida hasta que el río sale del nivel de evacuación.

1. Primeros 7 días: la estimación de corto plazo (motor.py).
2. Después: cómo bajó el río en crecidas pasadas de altura parecida.
Cada crecida pasada da una fecha posible. Se informa la del medio y el rango donde caen 6 de cada 10.
"""
from __future__ import annotations

from datetime import date, timedelta

NUNCA = 10_000  # esa crecida no llegó a bajar tanto en los 270 días registrados


def cuantil(xs, p):
    xs = sorted(xs)
    i = (len(xs) - 1) * p
    a = int(i)
    b = min(a + 1, len(xs) - 1)
    return xs[a] + (xs[b] - xs[a]) * (i - a)


def parecidas(eventos, pico, margen=1.5, minimo=8):
    """Crecidas con un pico a menos de 1,5 m del actual; si son pocas, las más altas."""
    e = [x for x in eventos if abs(x["peak_m"] - pico) <= margen]
    return e if len(e) >= minimo else sorted(eventos, key=lambda x: -x["peak_m"])[:minimo]


def con_peso(eventos, nino, veces=3):
    """En un año de El Niño, las crecidas de El Niño cuentan triple: el río tardó más en bajar (scripts/backtest.py)."""
    return [e for e in eventos for _ in range(veces if nino and e.get("nino") else 1)]


def escalar(e, pico, habitual):
    """Un río más alto baja más rápido: la bajada se escala por cuánto estaba cada crecida sobre su nivel habitual."""
    f = min(1.6, max(0.6, (pico - habitual) / (e["peak_m"] - habitual)))
    return [None if x is None else x * f for x in e["cm"]]


def dias_hasta(cm, objetivo_cm):
    """Días desde el pico hasta haber bajado 'objetivo_cm' (negativo)."""
    return next((d for d, x in enumerate(cm) if x is not None and x <= objetivo_cm), NUNCA)


def hubo_repunte(cm, dias=60, suba=50):
    """¿Hubo otra subida de medio metro o más dentro de los dos meses?"""
    minimo = 0
    for x in cm[:dias]:
        if x is not None:
            minimo = min(minimo, x)
            if x - minimo >= suba:
                return True
    return False


def frenar(niveles, tope=10):
    """Si al día 7 sigue subiendo, prolonga la subida frenándose al ritmo en que ya se venía frenando."""
    a, b = niveles[2] - niveles[1], niveles[-1] - niveles[-2]
    r = min(0.9, max(0.5, (b / a) ** (1 / (len(niveles) - 3)))) if a > 0 and b > 0 else 0.7
    out = list(niveles)
    while b * r >= 0.02 and len(out) - len(niveles) < tope:
        b *= r
        out.append(out[-1] + b)
    return out


def proyectar(hoy: date, h0, corto, eventos, evac, habitual=0.0, pico_oficial=None, max_dias=240, nino=False):
    """corto: 7 puntos {level_m, low_m, high_m}. Devuelve la curva y las fechas clave."""
    niveles = [h0] + [p["level_m"] for p in corto]
    n = len(corto)
    if max(niveles) == niveles[-1] and niveles[-1] > h0:
        niveles = frenar(niveles)
    base = len(niveles) - 1  # hasta acá, sin usar crecidas pasadas
    d_pico = max(range(base + 1), key=lambda k: niveles[k])
    h_pico, d0 = niveles[d_pico], base - d_pico
    ev = [e for e in parecidas(eventos, h_pico) if e["cm"][d0] is not None]
    pesados = [escalar(e, h_pico, habitual) if habitual else e["cm"] for e in con_peso(ev, nino)]
    # cada crecida pasada aporta su propia bajada, enganchada al último día proyectado
    curvas = [[None if x is None else niveles[base] + (x - cm[d0]) / 100 for x in cm[d0:]] for cm in pesados]
    semi = [(p["high_m"] - p["low_m"]) / 2 for p in corto]
    puntos = []
    for d in range(1, max_dias + 1):
        if d <= base:
            v = niveles[d]
            lo = hi = semi[min(d, n) - 1]
        else:
            vs = [c[d - base] for c in curvas if d - base < len(c) and c[d - base] is not None]
            if len(vs) < 5:
                break
            q1, v, q3 = (cuantil(vs, p) for p in (0.2, 0.5, 0.8))
            lo, hi = ((semi[-1] ** 2 + (v - q) ** 2) ** 0.5 for q in (q1, q3))
        fase = "subida" if d < d_pico and h_pico - v > 0.10 else "meseta" if h_pico - v <= 0.10 else "bajada"
        puntos.append({"date": (hoy + timedelta(days=d)).isoformat(), "level_m": round(v, 2), "low_m": round(v - lo, 2),
                       "high_m": round(v + hi, 2), "phase": fase})

    def cruce(nivel):
        ds = []
        for c in curvas:
            d = next((k for k in range(d_pico, base + 1) if niveles[k] <= nivel), None)
            if d is None:
                j = next((j for j, x in enumerate(c) if x is not None and x <= nivel), None)
                d = NUNCA if j is None else base + j
            ds.append(d)

        def fecha(p):
            x = cuantil(ds, p)
            return None if x > max_dias else (hoy + timedelta(days=round(x))).isoformat()

        return {"early": fecha(0.2), "mid": fecha(0.5), "late": fecha(0.8)}

    dias = [d_pico] + ([max(0, (date.fromisoformat(pico_oficial) - hoy).days)] if pico_oficial else [])
    r = {"points": puntos,
         "peak": {"from": (hoy + timedelta(days=min(dias))).isoformat(), "to": (hoy + timedelta(days=max(dias))).isoformat(), "level_m": round(h_pico, 2)},
         "minus_1m": cruce(h_pico - 1.0), "below_evac": cruce(evac) if evac and h_pico > evac else None,
         "cases": len(ev), "rebound_cases": sum(hubo_repunte(e["cm"]) for e in ev),
         "examples": [{"year": e["peak_date"][:4], "days_1m": d} for e in sorted(ev, key=lambda e: abs(e["peak_m"] - h_pico))
                      if (d := dias_hasta(e["cm"], -100)) != NUNCA][:3]}
    clave = r["below_evac"] or r["minus_1m"]
    fin = clave["mid"] if clave["late"] else clave["early"]  # sin rango cerrado no se da un día exacto
    if fin:  # la curva termina 10 días después de la fecha clave
        tope = (date.fromisoformat(fin) + timedelta(days=10)).isoformat()
        r["points"] = [p for p in puntos if p["date"] <= tope]
    return r


def juntar(rios, partes):
    """Eventos de una o más escalas. 'corrimiento' solo sirve para buscar crecidas de tamaño parecido;
    la bajada siempre se toma en cm dentro de su propia escala. La misma crecida no se cuenta dos veces."""
    out = []
    for rio, corrimiento in partes:
        for e in rios[rio]["events"]:
            f = date.fromisoformat(e["peak_date"])
            if all(abs((f - date.fromisoformat(x["peak_date"])).days) > 25 for x in out):
                out.append({**e, "peak_m": round(e["peak_m"] + corrimiento, 2)})
    return out


def estable(hoy: date, h0, banda7, banda30, dias=30):
    """Posadas: el lago no hace crecidas. Se muestra la altura de hoy con cuánto suele moverse."""
    pts = []
    for d in range(1, dias + 1):
        b = banda7 * (d / 7) ** 0.5 if d <= 7 else banda7 + (banda30 - banda7) * (d - 7) / 23
        pts.append({"date": (hoy + timedelta(days=d)).isoformat(), "level_m": h0, "low_m": round(h0 - b, 2), "high_m": round(h0 + b, 2), "phase": "meseta"})
    return pts
