"""¿Cuándo baja? Arma la curva, la sombra y las fechas a partir de la cuenta (cuenca.py) y de su error medido (certeza.py).

Las crecidas pasadas ya no entran en la cuenta: medido, la empeoraban. Se muestran como contexto.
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


def fases(h0, medio, d_pico, h_pico):
    """Subida, meseta o bajada. Cerca del punto más alto (a 10 cm o menos) es meseta. Lejos, manda cuánto cambió en 7 días."""
    lim, out = REGLAS["cambio_de_fase_m"], []
    for d in range(1, len(medio)):
        v = medio[d]
        c = v - medio[max(0, d - 7)]
        if h_pico - v <= 0.10:
            f = "meseta"
        elif d < d_pico:
            f = "subida"
        else:  # el primer tramo después de la meseta siempre es bajada
            f = "subida" if c >= lim else "meseta" if abs(c) < lim and "bajada" in out else "bajada"
        out.append(f)
    return out


def proyectar(hoy: date, h0, sendas, cert, evac, pico_oficial=None):
    """sendas: {poca, normal, mucha}, altura por día desde hoy (el lugar 0). cert: certeza.Certeza.
    La sombra es el error medido en otros años. Las fechas salen de donde la curva y los bordes de la sombra cruzan cada nivel."""
    tope = min(REGLAS["horizonte_maximo_dias"], len(sendas["normal"]) - 1)
    medio = sendas["normal"][:tope + 1]
    d_pico = max(range(min(30, tope) + 1), key=lambda k: medio[k])
    h_pico, dia = medio[d_pico], lambda x: None if x is None else (hoy + timedelta(days=x)).isoformat()  # noqa: E731
    bordes = [cert.borde(d) for d in range(tope + 1)]
    bajo, alto = [v + b[0] for v, b in zip(medio, bordes)], [v + b[1] for v, b in zip(medio, bordes)]
    puntos = [{"date": dia(d), "level_m": round(medio[d], 2), "low_m": round(bajo[d], 2), "high_m": round(alto[d], 2), "phase": f, "pct": cert.altura(d)}
              for d, f in enumerate(fases(h0, medio, d_pico, h_pico), 1)]

    def cruce(clave, nivel):
        pasa = lambda s: next((d for d in range(max(1, d_pico), tope + 1) if s[d] <= nivel), None)  # noqa: E731
        esc = {k: pasa(sendas[k]) for k in ("poca", "normal", "mucha")}
        a, z = pasa(bajo), pasa(alto)
        a = min((x for x in (a, esc["poca"]) if x), default=None)  # el rango también tiene que abarcar los tres escenarios de lluvia
        z = None if z is None or esc["mucha"] is None else max(z, esc["mucha"])
        vuelve = None
        if esc["mucha"]:  # con mucha lluvia, ¿vuelve a pasar el nivel?
            s = sendas["mucha"]
            b = next((d for d in range(esc["mucha"], tope + 1) if s[d] <= nivel - REGLAS["volver_a_subir_m"]), None)
            vuelve = b and next((d for d in range(b, tope + 1) if s[d] > nivel + 0.05), None)
        k = {"early": dia(a), "mid": dia(esc["normal"]), "late": dia(z), "scenarios": {n: dia(d) for n, d in esc.items()}, "back_above": dia(vuelve)}
        k["pct"], k["sure"] = cert.fecha(clave, k)
        return k

    r = {"minus_1m": cruce("minus_1m", h_pico - 1.0), "below_evac": cruce("below_evac", evac) if evac and h_pico > evac else None}
    p = cert.pct("peak")
    techo = round(h_pico + cert.s["peak_extra_cm"] / 100, 2) if p else None
    r["peak"] = {"level_m": round(h_pico, 2), "top_m": techo, "pct": p}
    clave = r["below_evac"] or r["minus_1m"]
    fin = clave["mid"] if clave["late"] else clave["early"]  # sin rango cerrado no se da un día exacto
    hasta = max((date.fromisoformat(fin) + timedelta(days=21)).isoformat(), dia(45)) if fin else dia(tope)
    r["points"] = [q for q in puntos if q["date"] <= hasta]
    return r


def contexto(eventos, pico, otro_hoy=None, otro_de=lambda e: None):
    """Crecidas pasadas parecidas, solo para contar qué pasó. Las más parecidas se eligen por la altura de este río y también por la del otro."""
    ev = parecidas(eventos, pico)
    con = [(abs(e["peak_m"] - pico) + (abs(o - otro_hoy) if otro_hoy is not None else 0), e) for e in ev for o in [otro_de(e)] if otro_hoy is None or o is not None]
    return {"cases": len(ev), "rebound_cases": sum(hubo_repunte(e["cm"]) for e in ev),
            "examples": [{"year": e["peak_date"][:4], "days_1m": d} for _, e in sorted(con, key=lambda x: x[0]) if (d := dias_hasta(e["cm"], -100)) != NUNCA][:3]}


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


def estable(hoy: date, h0, margen_cm, dias=30):
    """Posadas: el lago no hace crecidas. Se muestra la altura de hoy con cuánto suele moverse. margen_cm: {día: cm}."""
    t = {0: 0, **{int(k): v / 100 for k, v in margen_cm.items()}}
    pts = []
    for d in range(1, dias + 1):
        a, z = max(k for k in t if k < d), min(k for k in t if k >= d)
        b = t[a] + (t[z] - t[a]) * (d - a) / (z - a)
        pts.append({"date": (hoy + timedelta(days=d)).isoformat(), "level_m": h0, "low_m": round(h0 - b, 2), "high_m": round(h0 + b, 2), "phase": "meseta"})
    return pts
