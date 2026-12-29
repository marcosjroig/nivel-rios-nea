"""¿Cuándo baja? Proyecta la crecida hasta que el río sale del nivel de evacuación.

1. Primeros 7 días: la estimación de corto plazo (motor.py).
2. Después: cómo bajó el río en crecidas pasadas de altura parecida.
Cada crecida pasada da una fecha posible. Se informa la del medio y el rango donde caen 6 de cada 10.
"""
from __future__ import annotations

from datetime import date, timedelta

from reglas import REGLAS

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


def con_peso(eventos, nino, veces=REGLAS["el_nino"]["peso_crecidas_nino"]):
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


def _entre(tabla, d):
    """Valor para el día d entre los días medidos."""
    ks = sorted(tabla)
    if d <= ks[0] or d >= ks[-1]:
        return tabla[ks[0] if d <= ks[0] else ks[-1]]
    a, b = max(k for k in ks if k <= d), min(k for k in ks if k > d)
    return tabla[a] + (tabla[b] - tabla[a]) * (d - a) / (b - a)


def proyectar(hoy: date, h0, corto, eventos, evac, habitual=0.0, pico_oficial=None, max_dias=240, nino=False, lluvia=None, rio="parana", pisos=None, margen_cm=None):
    """corto: 7 puntos {level_m, low_m, high_m}. lluvia: {"paths": {poca, normal, mucha}, "peso": w} con alturas por día desde hoy; w puede cambiar con los días.
    margen_cm: {día: cm}, error medido con crecidas pasadas (data/prueba_diaria.json). La sombra nunca es más angosta.
    pisos: días mínimos del borde lento según los El Niño fuertes parecidos.
    Devuelve la curva y las fechas clave. Reglas en REGLAS.md, sección 2."""
    niveles = [h0] + [p["level_m"] for p in corto]
    n = len(corto)
    if max(niveles) == niveles[-1] and niveles[-1] > h0:
        niveles = frenar(niveles)
    base = len(niveles) - 1  # hasta acá, solo corto plazo
    d_pico = max(range(base + 1), key=lambda k: niveles[k])
    h_pico, d0 = niveles[d_pico], base - d_pico
    ev = [e for e in parecidas(eventos, h_pico) if e["cm"][d0] is not None]
    pesados = [escalar(e, h_pico, habitual) if habitual else e["cm"] for e in con_peso(ev, nino)]
    curvas = [[None if x is None else niveles[base] + (x - cm[d0]) / 100 for x in cm[d0:]] for cm in pesados]
    peso = (lluvia["peso"] if callable(lluvia["peso"]) else lambda d: lluvia["peso"]) if lluvia else lambda d: 0.0
    sendas = {"poca": list(niveles), "normal": list(niveles), "mucha": list(niveles)}
    for d in range(base + 1, max_dias + 1):
        vs = [c[d - base] for c in curvas if d - base < len(c) and c[d - base] is not None]
        if len(vs) < 5:
            break
        for nombre, q in (("poca", 0.2), ("normal", 0.5), ("mucha", 0.8)):
            hist = cuantil(vs, q)
            v, w = hist, peso(d)
            if w:
                p = lluvia["paths"][nombre]
                k = min(d, len(p) - 1)
                cola = cuantil(vs, 0.5) - cuantil([c[k - base] for c in curvas if c[k - base] is not None], 0.5) if d > k else 0.0
                v = (1 - w) * hist + w * (niveles[base] + p[k] - p[base] + cola)
            sendas[nombre].append(v)
    semi = [(p["high_m"] - p["low_m"]) / 2 for p in corto]
    medio, puntos = sendas["normal"], []
    for d in range(1, len(medio)):
        v = medio[d]
        s7 = semi[min(d, n) - 1] if d <= base else semi[-1]
        minimo = _entre(margen_cm, d) / 100 if margen_cm and d > n else 0.0
        lo = s7 if d <= base else (s7 ** 2 + (v - min(sendas["poca"][d], v)) ** 2) ** 0.5
        hi = s7 if d <= base else (s7 ** 2 + (max(sendas["mucha"][d], v) - v) ** 2) ** 0.5
        lo, hi = max(lo, minimo), max(hi, minimo)
        fase = "subida" if d < d_pico and h_pico - v > 0.10 else "meseta" if h_pico - v <= 0.10 else "bajada"
        puntos.append({"date": (hoy + timedelta(days=d)).isoformat(), "level_m": round(v, 2), "low_m": round(v - lo, 2),
                       "high_m": round(v + hi, 2), "phase": fase})
    margen = REGLAS["margen_minimo_dias"][rio]
    dia = lambda x: None if x is None else (hoy + timedelta(days=x)).isoformat()  # noqa: E731

    solo_nino = [escalar(e, h_pico, habitual) if habitual else e["cm"] for e in ev if e["nino"]] if nino else []

    def cruce(nivel, piso=None):
        c = {k: next((d for d in range(d_pico, len(s)) if s[d] <= nivel), None) for k, s in sendas.items()}
        cerca = lambda x: x if x is not None and x <= REGLAS["horizonte_maximo_dias"] else None  # noqa: E731
        m, a, z = cerca(c["normal"]), c["poca"], cerca(c["mucha"])
        a = min(x for x in (a, m - margen["antes"] if m else None, NUNCA) if x is not None)
        z = None if z is None or m is None else max(z, m + margen["despues"])
        if z and len(solo_nino) >= 5:
            lento = cuantil([min(271, dias_hasta(x, round((nivel - h_pico) * 100))) for x in solo_nino], REGLAS["borde_lento_nino"])
            z = cerca(max(z, d_pico + round(lento)))
        if z and piso:  # lo que tardó el más rápido de los El Niño fuertes parecidos
            z = cerca(max(z, piso))
        vuelve = None
        if c["mucha"] is not None:  # con mucha lluvia, ¿vuelve a pasar el nivel?
            s, piso = sendas["mucha"], nivel - REGLAS["volver_a_subir_m"]
            bajo = next((d for d in range(c["mucha"], len(s)) if s[d] <= piso), None)
            vuelve = bajo and cerca(next((d for d in range(bajo, len(s)) if s[d] > nivel + 0.05), None))
        return {"early": None if cerca(a) is None else dia(max(d_pico, a, 1)), "mid": dia(m), "late": dia(z),
                "scenarios": {k: dia(cerca(v)) for k, v in c.items()}, "back_above": dia(vuelve)}

    dias = [d_pico] + ([max(0, (date.fromisoformat(pico_oficial) - hoy).days)] if pico_oficial else [])
    r = {"points": puntos,
         "peak": {"from": dia(min(dias)), "to": dia(max(dias)), "level_m": round(h_pico, 2)},
         "minus_1m": cruce(h_pico - 1.0, (pisos or {}).get("minus_1m")), "below_evac": cruce(evac, (pisos or {}).get("evac")) if evac and h_pico > evac else None,
         "cases": len(ev), "rebound_cases": sum(hubo_repunte(e["cm"]) for e in ev), "rain_weight": round(peso(30), 2),
         "examples": [{"year": e["peak_date"][:4], "days_1m": d} for e in sorted(ev, key=lambda e: abs(e["peak_m"] - h_pico))
                      if (d := dias_hasta(e["cm"], -100)) != NUNCA][:3]}
    clave = r["below_evac"] or r["minus_1m"]
    fin = clave["mid"] if clave["late"] else clave["early"]  # sin rango cerrado no se da un día exacto
    if fin:
        tope = (date.fromisoformat(fin) + timedelta(days=21)).isoformat()
        r["points"] = [p for p in puntos if p["date"] <= max(tope, dia(45))]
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
