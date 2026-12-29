"""La cuenta de la altura futura, de 1 a 120 días. Python puro; la calibración está en calibrar_lluvia.py.

Cada variable tiene un nombre que dice cómo se arma, y la calibración y la página usan la misma receta (REGLAS.md, "modelo"):
  d:puerto:a:b    cuánto cambió la altura de ese puerto entre hace b días y hace a días, en su propia escala
  n:puerto        cuánto está hoy ese puerto por encima de su altura del medio
  x:puerto1:puerto2   producto de dos n: los dos ríos altos a la vez se frenan entre sí
  r:lugar:a:b     lluvia caída en ese lugar entre hace b días y hace a días
  f:lugar         lluvia que falta caer
  oni, cst        El Niño y término fijo
En lugar de un puerto puede ir uno de los CAUDALES, en miles de m3/s y de hace unos días, que es lo último publicado.
Nunca se resta la altura de un puerto de la de otro.
"""
from __future__ import annotations

from datetime import date, timedelta

VENTANAS = ((0, 3), (3, 8), (8, 15), (15, 30), (30, 60), (60, 120))  # días hacia atrás
CAMBIOS = ((0, 1), (1, 3), (3, 7), (7, 14))
GRUPOS = {  # afluentes que se mueven juntos
    "paraguay_medio": ["norte_paraguay", "chaco", "asuncion_central", "tebicuary"], "paraguay_arriba": ["norte_paraguay", "chaco", "asuncion_central"],
    "pantanal": ["pantanal"], "andes": ["pilcomayo", "bermejo"],
    "parana_medio": ["ivai_piquiri", "iguazu", "misiones", "paranapanema"], "parana_alto": ["paranaiba", "grande", "tiete"]}

# Agua que va hacia Itaipú: qué series se suman. Entre las cinco últimas y Porto Primavera no hay agua contada dos veces
CAUDALES = {"q_arriba": ["porto_primavera", "paranapanema"], "q_medio": ["ivai", "piquiri", "ivinhema", "amambai", "iguatemi"]}
CLAVE = {k: ("q_af_" if g == "q_arriba" else "q_") + k for g, v in CAUDALES.items() for k in v}  # cómo se llama cada una en insumos.json


def nombres(m, respaldo=False):
    """Variables de la cuenta de una ciudad. m: su parte de REGLAS["modelo"]. El respaldo usa solo el propio puerto y la lluvia de cada afluente."""
    py = m.get("paraguay", [])  # puertos del Paraguay río arriba, que publica la DMH
    yo, otros, niveles = m["propio"], [] if respaldo else m["puertos"] + py, [] if respaldo else m["niveles"] + py
    x = [f"d:{p}:{a}:{b}" for p in [yo, *otros] for a, b in CAMBIOS] + [f"n:{p}" for p in [yo, *niveles]]
    if not respaldo and m.get("frenado"):
        q = m["frenado"]
        x += [f"d:{q}:0:7", f"x:{q}:{yo}", f"x:{q}:{q}", f"x:{yo}:{yo}"]
    lugares = [i for g in m["lluvia"] for i in GRUPOS[g]] if respaldo else m["lluvia"]
    x += [f"r:{g}:{a}:{b}" for g in lugares for a, b in (VENTANAS[:5] if respaldo else VENTANAS)]
    return x + ["oni", "cst"] + [f"f:{g}" for g in m["lluvia"]]


def con_caudales(m):
    """Las mismas variables de la cuenta principal y, al final, los caudales de los ríos que van a Itaipú."""
    return nombres(m) + [f"d:{q}:{a}:{b}" for q in CAUDALES for a, b in CAMBIOS] + [f"n:{q}" for q in CAUDALES]


def opciones(m):
    """Las cuentas de una ciudad, de la mejor a la que pide menos datos: si a una le falta un puerto, se usa la siguiente."""
    medio = [("sin_paraguay", nombres({k: v for k, v in m.items() if k != "paraguay"}))] if m.get("paraguay") else []
    antes = [("con_caudales", con_caudales(m))] if m.get("caudales") else []
    return [*antes, ("principal", nombres(m)), *medio, ("respaldo", nombres(m, True))]


ALTO = {"principal": "alto", "sin_paraguay": "alto_sin_paraguay"}  # cómo se llama, en modelo_lluvia.json, la que aprendió solo de río alto


def solo_rio_alto(m, h0):
    """¿Con esta altura toca la cuenta que aprendió solo de días de río alto? Tiene las mismas variables que la principal."""
    return "aprende_rio_alto_m" in m and h0 > m["evac_m"] - m["aprende_rio_alto_m"]


def media_areal(por_afluente, areas, grupo):
    """Lluvia diaria de un grupo: promedio pesado por la superficie de cada afluente."""
    ids = [i for i in GRUPOS[grupo] if i in por_afluente]
    total = sum(areas[i] for i in ids)
    return [sum((por_afluente[i][d] or 0) * areas[i] for i in ids) / total for d in range(len(por_afluente[ids[0]]))]


def acumulado(serie, desde, hasta):
    """mm caídos entre 'desde' y 'hasta' días atrás. serie: del día más viejo al más nuevo."""
    n = len(serie)
    return sum(serie[max(0, n - hasta):n - desde])


def rasgos(cuales, alturas, lluvias, oni, medianas):
    """alturas: {puerto: últimos 15 días, el último es hoy}. lluvias: {lugar: serie diaria hasta hoy}. Las f: se calculan aparte, por horizonte."""
    x = {}
    for c in cuales:
        t = c.split(":")
        if t[0] == "d":
            x[c] = alturas[t[1]][-1 - int(t[2])] - alturas[t[1]][-1 - int(t[3])]
        elif t[0] == "n":
            x[c] = alturas[t[1]][-1] - medianas[t[1]]
        elif t[0] == "x":
            x[c] = (alturas[t[1]][-1] - medianas[t[1]]) * (alturas[t[2]][-1] - medianas[t[2]])
        elif t[0] == "r":
            x[c] = acumulado(lluvias[t[1]], int(t[2]), int(t[3]))
        elif t[0] != "f":
            x[c] = oni if c == "oni" else 1.0
    return x


def futura(prevista, clima_mes, hoy: date, k, factor):
    """mm esperados en los próximos k días: primero el pronóstico, después lo típico del mes (con o sin El Niño) por 'factor'."""
    t = 0.0
    for d in range(1, k + 1):
        t += prevista[d - 1] if d <= len(prevista) else clima_mes[(hoy + timedelta(days=d)).month - 1] * factor
    return t


def sin_tope(c):
    """El tope no corre para el ritmo medido del río: si creció rápido, creció rápido."""
    return c.startswith("d:") or c == "cst"


def suavizar(pts, cuales):
    """Cada plazo se calcula por separado y la curva quedaba con serruchos que no son del río. En esos días se promedia con la recta entre los plazos vecinos."""
    return [(k, v if k not in cuales else (v + pts[j - 1][1] + (pts[j + 1][1] - pts[j - 1][1]) * (k - pts[j - 1][0]) / (pts[j + 1][0] - pts[j - 1][0])) / 2) for j, (k, v) in enumerate(pts)]


def trayectoria(h0, x, modelo, fut, tope=None, suaves=()):
    """Altura para cada día 0..120. fut(grupo, k) -> mm esperados.
    tope: un dato más raro que 'tope' desvíos cuenta como 'tope'. La cuenta no puede saber qué pasa con algo que nunca vio."""
    def cambio(k, m):
        v = 0.0
        for c, b, mu, sd in zip(modelo["features"], m["coef"], m["mean"], m["sd"]):  # la principal no tiene coeficientes para los caudales, que van al final
            z = ((fut(c[2:], k) if c.startswith("f:") else x[c]) - mu) / sd
            v += b * (z if tope is None or sin_tope(c) else max(-tope, min(tope, z)))
        return v

    pts, otra = [(0, h0)], modelo.get("half", {})  # half: en esos plazos se promedia con la cuenta que además mira los caudales
    for k, m in modelo["horizons"].items():
        v = cambio(int(k), m)
        pts.append((int(k), h0 + ((v + cambio(int(k), otra[k])) / 2 if k in otra else v)))
    return por_dia(suavizar(sorted(pts), suaves))


def por_dia(pts):
    """Une con rectas los días calculados: [(día, valor)] -> un valor por día desde 0."""
    out, j = [], 0
    for d in range(pts[-1][0] + 1):
        while d > pts[j + 1][0]:
            j += 1
        (a, u), (b, w) = pts[j], pts[j + 1]
        out.append(u + (w - u) * (d - a) / (b - a))
    return out


def rellenar(v, hueco):
    """Une con una recta los huecos de hasta 'hueco' días que tienen dato a los dos lados, igual que en la calibración."""
    v, i = list(v), 0
    while i < len(v):
        if v[i] is None:
            j = i
            while j < len(v) and v[j] is None:
                j += 1
            if i and j < len(v) and j - i <= hueco:
                for k in range(i, j):
                    v[k] = v[i - 1] + (v[j] - v[i - 1]) * (k - i + 1) / (j - i + 1)
            i = j
        i += 1
    return v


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
