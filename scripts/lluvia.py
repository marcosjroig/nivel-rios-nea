"""Efecto de la lluvia sobre la altura del río, de 3 a 120 días. Python puro; la calibración está en calibrar_lluvia.py."""
from __future__ import annotations

from datetime import date, timedelta

VENTANAS = ((0, 3), (3, 8), (8, 15), (15, 30), (30, 60), (60, 120))  # días hacia atrás
GRUPOS = {  # afluentes que se mueven juntos
    "paraguay_medio": ["norte_paraguay", "chaco", "asuncion_central", "tebicuary"], "pantanal": ["pantanal"], "andes": ["pilcomayo", "bermejo"],
    "parana_medio": ["ivai_piquiri", "iguazu", "misiones", "paranapanema"], "parana_alto": ["paranaiba", "grande", "tiete"]}


def media_areal(por_afluente, areas, grupo):
    """Lluvia diaria de un grupo: promedio pesado por la superficie de cada afluente."""
    ids = [i for i in GRUPOS[grupo] if i in por_afluente]
    total = sum(areas[i] for i in ids)
    return [sum((por_afluente[i][d] or 0) * areas[i] for i in ids) / total for d in range(len(por_afluente[ids[0]]))]


def acumulado(serie, desde, hasta):
    """mm caídos entre 'desde' y 'hasta' días atrás. serie: del día más viejo al más nuevo."""
    n = len(serie)
    return sum(serie[max(0, n - hasta):n - desde])


def rasgos(niveles, lluvias, oni, mediana, otro=None, mediana_otro=0.0):
    """niveles: últimos 15 días de altura, el último es hoy. lluvias: {grupo: serie diaria hasta hoy}."""
    x = {"d1": niveles[-1] - niveles[-2], "d3": niveles[-2] - niveles[-4], "d7": niveles[-4] - niveles[-8], "d14": niveles[-8] - niveles[-15],
         "lev": niveles[-1] - mediana, "oni": oni, "cst": 1.0}
    if otro:  # altura del otro río, últimos 8 días
        x["py"], x["py7"] = otro[-1] - mediana_otro, otro[-1] - otro[-8]
    for g, s in lluvias.items():
        for a, b in VENTANAS:
            x[f"{g}_{a}_{b}"] = acumulado(s, a, b)
    return x


def rasgos_afluentes(x, por_afluente):
    """Cambia la lluvia por grupo por la de cada afluente. x: salida de rasgos()."""
    out = {k: v for k, v in x.items() if not any(k.startswith(g + "_") for g in GRUPOS)}
    for i, s in por_afluente.items():
        for a, b in VENTANAS[:5]:
            out[f"{i}_{a}_{b}"] = acumulado(s, a, b)
    return out


def rasgos_caudal(nombre, serie, mediana):
    """serie: caudal diario en miles de m³/s, 8 valores, el último es el más nuevo que se conoce (el de ayer)."""
    return {f"q_{nombre}_n": serie[-1] - mediana, f"q_{nombre}_d2": serie[-1] - serie[-3], f"q_{nombre}_d7": serie[-3] - serie[-8]}


def futura(prevista, clima_mes, hoy: date, k, factor):
    """mm esperados en los próximos k días: primero el pronóstico, después lo típico de un año de El Niño por 'factor'."""
    t = 0.0
    for d in range(1, k + 1):
        t += prevista[d - 1] if d <= len(prevista) else clima_mes[(hoy + timedelta(days=d)).month - 1] * factor
    return t


def trayectoria(h0, x, modelo, fut, tope=None):
    """Altura para cada día 0..120. fut(grupo, k) -> mm esperados.
    tope: un dato más raro que 'tope' desvíos cuenta como 'tope'. La cuenta no puede saber qué pasa con algo que nunca vio."""
    pts = [(0, h0)]
    for k, m in ((int(k), m) for k, m in modelo["horizons"].items()):
        v = 0.0
        for c, b, mu, sd in zip(modelo["features"], m["coef"], m["mean"], m["sd"]):
            z = ((fut(c[4:], k) if c.startswith("fut_") else x[c]) - mu) / sd
            v += b * (z if tope is None or c == "cst" else max(-tope, min(tope, z)))
        pts.append((k, h0 + v))
    pts.sort()
    out, j = [], 0
    for d in range(pts[-1][0] + 1):
        while d > pts[j + 1][0]:
            j += 1
        (a, u), (b, w) = pts[j], pts[j + 1]
        out.append(u + (w - u) * (d - a) / (b - a))
    return out


def serie_afluente(medida, prevista, hoy: date, dias=125):
    """Une lo medido con lo más reciente. Devuelve (mm por día hasta hoy inclusive, mm por día desde mañana)."""
    ult = max(medida) if medida else ""
    todo = {**{k: v for k, v in (prevista or {}).items() if k > ult}, **medida}
    pasado = [todo.get((hoy - timedelta(days=i)).isoformat()) for i in range(dias - 1, -1, -1)]
    futuro, d = [], hoy + timedelta(days=1)
    while d.isoformat() in todo:
        futuro.append(todo[d.isoformat()])
        d += timedelta(days=1)
    return pasado, futuro


def comparar_con_historia(hist, desde: date, hasta: date, mm):
    """Lluvia del mismo tramo del año en 1981-2025. hist: {'from', 'rain' (lista diaria)}."""
    ini, tot = date.fromisoformat(hist["from"]), {}
    for y in range(1981, desde.year + (hasta.year - desde.year)):
        try:
            a, b = desde.replace(year=y), hasta.replace(year=y + hasta.year - desde.year)
        except ValueError:
            continue
        s = hist["rain"][(a - ini).days:(b - ini).days + 1]
        if (a - ini).days >= 0 and len(s) == (b - a).days + 1 and None not in s:
            tot[y] = sum(s)
    normal = sum(v for y, v in tot.items() if 1991 <= y <= 2020) / max(1, sum(1 for y in tot if 1991 <= y <= 2020))
    return {"mm": round(mm), "normal_mm": round(normal), "ratio": round(mm / normal, 2) if normal else None,
            "rank": 1 + sum(v > mm for v in tot.values()), "years": len(tot) + 1, "next_highest": max(((round(v), y) for y, v in tot.items()), default=None)}
