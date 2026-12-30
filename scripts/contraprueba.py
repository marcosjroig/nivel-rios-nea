"""La contraprueba: la cuenta al revés. El río subió: ¿de dónde vino el agua? Y si un dato falta o no cierra con sus vecinos, ¿cuánto debería ser?

Python puro, sin red. Los números (tiempos de viaje, curvas, márgenes, umbrales) salen de data/contraprueba.json, que escribe scripts/medir_contraprueba.py.
Reglas en REGLAS.md, "La contraprueba"; medición en docs/METODO.md.

Lo que devuelve bloque(), y queda en estado["basin"]["balance"]. Es None si no alcanza para calcular: la página sigue sin ese bloque.
{
  "date": "2026-12-28",                       día de la altura de Corrientes que se reparte
  "total":    {"m3s": 47000, "margin_m3s": 2500},   agua que pasa por Corrientes. margin: 8 de cada 10 veces cae dentro de m3s ± margin
  "paraguay": {"m3s": …, "margin_m3s": …, "pct": 21, "pct_range": [18, 24]},
  "parana":   {"m3s": …, "margin_m3s": …, "pct": 79, "pct_range": [76, 82]},     paraguay + parana = total
  "parts": [{"id": "itaipu" | "iguazu" | "resto_parana" | "paraguay", "name", "m3s", "margin_m3s", "days": [4, 7], "deduced": false}],
                                               days: días que tarda en llegar a Corrientes. deduced: true si algún dato de esa parte es deducido, no medido.
                                               "resto_parana" sale por diferencia: puede dar negativo, y quiere decir "casi nada"
  "change": {"days": 7, "from": "2026-12-21", "total_m3s": …, "margin_m3s": …, "clear": true, "parts": [{"id", "name", "m3s"}]} o null
                                               clear false: el cambio es más chico que el margen y no se reparte
  "closes": true,                              false: la suma de los ríos y la altura de Corrientes se separan más que lo habitual (el margen ya viene ensanchado)
  "gap_m3s": 3100,                             suma de los ríos menos lo que da la altura de Corrientes
  "doubtful": [{"id": "yacyreta" | "itaipu" | "iguazu" | "paraguay", "name", "date", "reason": "falta" | "absurdo" | "repetido" | "no_cierra",
                "published_m3s": 21000 o null, "deduced_m3s": 30000 o null, "margin_m3s": 2400 o null, "text"}],
                                               deduced_m3s es SIEMPRE "deducido, no medido"
  "text": "…",                                 una o dos frases para un vecino
  "change_text": "…" o null, "detail": "…"     el cambio de la semana; de dónde sale cada número
}
"""
from __future__ import annotations

import json
from bisect import bisect_right
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import motor as m

ARCHIVO = Path(__file__).resolve().parent.parent / "data" / "contraprueba.json"
NOMBRE = {"yacyreta": "Yacyretá", "itaipu": "Itaipú", "iguazu": "el Iguazú", "paraguay": "el Paraguay en Formosa"}
# nombre corto -> serie de data/insumos.json
SERIES = {"yacyreta": "q_yacyreta_out", "itaipu": "q_itaipu_out", "iguazu": "q_af_iguazu", "andresito": "q_andresito",
          **{"h_" + p: "h_" + p for p in ("corrientes", "formosa", "clorinda", "asuncion", "itaibate", "itati", "iguazu")}}


# ---------------------------------------------------------------- piezas
def tabla(x, pares):
    """Recta entre pares [x, y]. Fuera de la tabla sigue la última pendiente."""
    xs = [p[0] for p in pares]
    i = min(max(bisect_right(xs, x), 1), len(xs) - 1)
    (x0, y0), (x1, y1) = pares[i - 1], pares[i]
    return y0 + (x - x0) * (y1 - y0) / (x1 - x0)


def valor(s, dia, rasgo):
    """'itaipu:1' = Itaipú el día anterior. 'h_itati:-2:2' = altura de Itatí dos días después, al cuadrado. None si falta."""
    n, atraso, *pot = rasgo.split(":")
    v = s.get(n, {}).get(dia - timedelta(days=int(atraso)))
    return None if v is None else v ** int(pot[0]) if pot else v


def lineal(s, dia, mod):
    v = [valor(s, dia, r) for r in mod["features"]]
    return None if None in v else mod["intercept"] + sum(c * x for c, x in zip(mod["coef"], v))


def viaje(s, nombre, dia, pesos):
    """Lo que pasó por 'nombre' y está llegando ahora: promedio de varios días, cada uno con su peso medido."""
    v = [s.get(nombre, {}).get(dia - timedelta(days=int(k))) for k in pesos]
    return None if None in v else sum(p * x for p, x in zip(pesos.values(), v))


def lecturas(series, cuales=SERIES):
    """{nombre: {día: valor}} con las series de insumos.json. La lectura de las 0 h cuenta para ese día."""
    out = {}
    for n, k in cuales.items():
        d = {}
        for t, v in (series.get(k) or {}).get("points", []):
            if v is not None:
                d[m.parse_t(t).astimezone(m.ART).date()] = v
        out[n] = d
    return out


# ---------------------------------------------------------------- cuánto tarda el agua: el único lugar de donde salen esos días
def alto(h, c):
    """'high' si el río está alto en Corrientes: ahí el agua tarda más. Sin lectura, 'low'."""
    return "high" if h is not None and h >= c["travel"]["high_from_m"] else "low"


def llegada(nodo, ciudad, h, conf=None):
    """[desde, hasta] días que tarda el agua de una represa o del Iguazú en llegar a una ciudad del Paraná, según la altura h de Corrientes.
    None si ese par no está medido. Lo usan la tabla, los textos y el reparto."""
    c = conf or configuracion()
    r = c["travel"]["days"].get(ciudad, {}).get(nodo)
    return r and list(r[alto(h, c)])


def llegada_lluvia(region, ciudad, h, conf=None):
    """[desde, hasta] días entre que llueve en una región y se nota en la ciudad. None si no está medido."""
    c = conf or configuracion()
    r = c["travel"]["rain"].get("paraguay" if region == "paraguay_norte" else region, {}).get(ciudad)  # la zona de Asunción para arriba usa lo medido para el Paraguay
    return r and list(r[alto(h, c)])


def dia_fuerte(h, conf=None):
    """El día en que más pesa en Corrientes lo que soltó Yacyretá."""
    c = conf or configuracion()
    w = c["travel"]["yacyreta"][alto(h, c)]
    return int(max(w, key=w.get))


@lru_cache(1)
def configuracion():
    return json.loads(ARCHIVO.read_text("utf-8"))


# ---------------------------------------------------------------- deducir un dato y dudar de lo publicado
def deducir(s, quien, dia, c):
    """(valor, margen) sin usar lo que publicó 'quien'. Prueba las cuentas de menor a mayor error medido. (None, None) si no alcanza."""
    for mod in c["deduce"][quien]:
        v = lineal(s, dia, mod)
        if v is not None and v > 0:
            return v, mod["margin_rel"] * v
    return None, None


def repetidos(d, dia):
    """Cuántos días seguidos, hasta 'dia', se publicó exactamente el mismo número."""
    n = 1
    while d.get(dia) is not None and d.get(dia - timedelta(days=n)) == d[dia]:
        n += 1
    return n


def dudar(s, quien, dia, c):
    """Motivo por el que no se puede confiar en un dato, o None. Para "no cierra" hacen falta dos testigos que no comparten datos: uno solo puede ser el equivocado."""
    u, d = c["doubt"][quien], s.get(quien, {})
    v = d.get(dia)
    if v is None:
        return "falta"
    if not u["min"] <= v <= u["max"]:
        return "absurdo"
    testigos = [(lineal(s, dia, t), t["limit_rel"], t["limit_repeated_rel"]) for t in u["witnesses"]]
    if not testigos or any(p is None or p <= 0 for p, _, _ in testigos):
        return None
    r = [(v / p - 1, a, b) for p, a, b in testigos]
    if all(x > a for x, a, _ in r) or all(x < -a for x, a, _ in r):
        return "no_cierra"
    if repetidos(d, dia) >= c["repeated_days"] and (all(x > b for x, _, b in r) or all(x < -b for x, _, b in r)):
        return "repetido"
    return None


# ---------------------------------------------------------------- el reparto
def caudal_corrientes(h, sube, c):
    """m³/s según la altura y cuánto cambió en 3 días: con la misma altura, un río que sube lleva más agua que uno que baja."""
    k = c["corrientes"]
    return tabla(h, k["table"]) + tabla(h, k["rise_m3s_per_m"]) * max(-k["rise_cap_m"], min(k["rise_cap_m"], sube))


def caudal_paraguay(s, dia, c):
    """Lo que entrega el Paraguay: el caudal de Formosa más lo que se suma después (Tebicuary y Bermejo), con el freno del Paraná alto."""
    h, hc = s["h_formosa"].get(dia), s["h_corrientes"].get(dia)
    k = c["paraguay"]
    if h is None:
        v = lineal(s, dia, k["without_formosa"])
        return None if v is None else (v, True)
    return k["a"] * tabla(h, k["formosa_table"]) + k["b_high_parana"] * max(0, hc - k["high_from_m"]) + k["c"], False


def reparto(s, dia, c):
    """Balance de un día, en m³/s. Tres medidas que tienen que cerrar (total = Paraná + Paraguay): la diferencia se reparte según cuánto suele errar cada una."""
    h, h3 = s["h_corrientes"].get(dia), s["h_corrientes"].get(dia - timedelta(days=3))
    if h is None:
        return None
    nivel = alto(h, c)
    v = {k: viaje(s, k, dia, c["travel"][k][nivel]) for k in ("yacyreta", "itaipu", "iguazu")}
    g = caudal_paraguay(s, dia, c)
    if g is None:
        return None
    t, (g, sin_formosa) = caudal_corrientes(h, 0 if h3 is None else h - h3, c), g
    e = c["error"]
    st, sg = tabla(h, e["corrientes_rel"]) * t, (e["paraguay_rel"] * (1.5 if sin_formosa else 1)) * g
    if v["yacyreta"] is None:  # sin Yacyretá: todo el Paraná sale por diferencia
        p, tt, r, s2, ancho = t - g, t, None, None, 1.3
    else:
        p, sp = v["yacyreta"], e["parana_rel"] * v["yacyreta"]
        r, s2 = p + g - t, st ** 2 + sp ** 2 + sg ** 2
        ancho = max(1.0, abs(r) / (e["open_from_sigmas"] * s2 ** .5))  # si no cierra, el margen se abre
        tt, p, g = t + r * st ** 2 / s2, p - r * sp ** 2 / s2, g - r * sg ** 2 / s2
    mr = {k: x[nivel] * ancho for k, x in e["margin_rel"].items()}
    o = {"total": tt, "parana": p, "paraguay": g, "m_total": mr["total"] * tt, "m_parana": mr["parana"] * p, "m_paraguay": mr["paraguay"] * g * (1.5 if sin_formosa else 1), "gap": r,
         "closes": r is None or abs(r) <= e["open_from_sigmas"] * s2 ** .5, "level": nivel, "itaipu": v["itaipu"], "iguazu": v["iguazu"], "formosa": not sin_formosa}
    if v["itaipu"] is not None and v["iguazu"] is not None:
        o["resto"] = p - v["itaipu"] - v["iguazu"]
        o["m_itaipu"], o["m_iguazu"] = e["itaipu_margin_rel"] * v["itaipu"], e["iguazu_margin_rel"] * v["iguazu"]
        o["m_resto"] = (o["m_parana"] ** 2 + o["m_itaipu"] ** 2 + o["m_iguazu"] ** 2) ** .5
    return o


# ---------------------------------------------------------------- textos
def _n(v):
    return f"{int(round(abs(v), -2)):,}".replace(",", ".")


def _f(d):
    return f"{d.day}/{d.month}"


def _lista(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " y " + xs[-1]


def _duda(q, dia, motivo, pub, ded, mar, nombres=NOMBRE):
    n = nombres[q]
    N = n[0].upper() + n[1:]
    s = {"falta": f"{N} no publicó cuánta agua pasó el {_f(dia)}.",
         "absurdo": f"{N} publicó {_n(pub or 0)} m³/s para el {_f(dia)}: es un número imposible para ese río.",
         "repetido": f"{N} publica el mismo número hace varios días ({_n(pub or 0)} m³/s), pero el río arriba y abajo cambió. El dato es dudoso.",
         "no_cierra": f"{N} publicó {_n(pub or 0)} m³/s para el {_f(dia)}, pero no coincide con lo que se midió más arriba ni más abajo. El dato es dudoso."}[motivo]
    return s + (f" Por los ríos vecinos serían unos {_n(ded)} m³/s, {_n(mar)} más o menos (deducido, no medido)." if ded is not None else " No alcanzan los datos para deducirlo.")


def _reparto_texto(o, dias):
    """Cuántos m³/s vienen de cada río. Corto: entra en tres renglones de celular. Los márgenes van en el detalle."""
    s = f"Por Corrientes pasan unos {_n(o['total'])} m³/s: {_n(o['parana'])} del Paraná y {_n(o['paraguay'])} del Paraguay."
    if o["itaipu"] is not None:
        s += f" Del Paraná, {_n(o['itaipu'])} salieron de Itaipú hace {dias[0]} a {dias[1]} días."
    return s


def serie_paraguay(series, conf=None):
    """Caudal diario del Paraguay al llegar al Paraná, con la altura de Formosa. Un solo valor del Paraguay para toda la página."""
    c, s = conf or configuracion(), lecturas(series)
    v = {d: caudal_paraguay(s, d, c) for d in s["h_formosa"] if d in s["h_corrientes"]}
    return {"unit": "m3/s", "points": [[d.isoformat(), round(x[0])] for d, x in sorted(v.items()) if x]}


def cambio(hoy, antes, dias, desde, c):
    """Cuánto cambió el agua en Corrientes y qué puso cada río. Solo se reparte si el cambio es más grande que el margen medido."""
    d = {k: hoy[k] - antes[k] for k in ("total", "paraguay")}
    margen = c["error"]["change_margin_rel"] * hoy["total"]
    partes = [("paraguay", "el Paraguay", d["paraguay"])]
    if "resto" in hoy and "resto" in antes:
        partes += [(k, n, hoy[q] - antes[q]) for k, n, q in (("itaipu", "Itaipú", "itaipu"), ("iguazu", "el Iguazú", "iguazu"), ("resto_parana", "los demás ríos y lluvias del Paraná", "resto"))]
    else:
        partes.append(("resto_parana", "el Paraná", hoy["parana"] - antes["parana"]))
    claro = abs(d["total"]) > margen
    out = {"days": dias, "from": desde.isoformat(), "total_m3s": redondo(d["total"]), "margin_m3s": redondo(margen), "clear": claro,
           "parts": [{"id": k, "name": n, "m3s": redondo(v)} for k, n, v in sorted(partes, key=lambda x: -abs(x[2]))]}
    sube = d["total"] > 0
    if not claro:
        mueven = [x for x in sorted(partes, key=lambda x: -abs(x[2])) if abs(x[2]) > margen]
        t = f"En {dias} días el agua que pasa por Corrientes cambió poco: menos que el margen de esta cuenta ({_n(margen)} m³/s)."
        if mueven:
            t += " Pero cambió de dónde viene: " + _lista([f"{n}, unos {_n(v)} m³/s {'más' if v > 0 else 'menos'}" for _, n, v in mueven]) + "."
        return out, t
    piso = max(.1 * abs(d["total"]), .25 * margen)
    favor = sorted((x for x in partes if (x[2] > 0) == sube and abs(x[2]) >= piso), key=lambda x: -abs(x[2]))
    contra = sorted((x for x in partes if (x[2] > 0) != sube and abs(x[2]) >= piso), key=lambda x: -abs(x[2]))
    que = lambda xs, signo: _lista([f"{n} ({signo}{_n(v)} m³/s)" for _, n, v in xs])  # noqa: E731
    t = f"En {dias} días pasan unos {_n(d['total'])} m³/s {'más' if sube else 'menos'} por Corrientes."
    if favor:
        t += f" {'Puso más agua' if sube else 'Trajo menos agua'}: {que(favor, '+' if sube else '−')}."
    if contra:
        t += f" En contra: {que(contra, '−' if sube else '+')}."
    return out, t


def redondo(v):
    return int(round(v, -2))


# ---------------------------------------------------------------- todo junto
def bloque(series, conf=None):
    c = conf or configuracion()
    s = lecturas(series)
    if not s["h_corrientes"]:
        return None
    hoy = max(s["h_corrientes"])
    s["h_corrientes"] = completar(s["h_corrientes"], hoy)
    # Itaipú y el Iguazú llegan un día más tarde que el INA: que falte el dato de hoy no es una falta
    espera = {"yacyreta": 0, "itaipu": 1, "iguazu": 1}
    limpio, dudas, deducidos = {k: dict(v) for k, v in s.items()}, [], {}
    for q in espera:
        ultimo = hoy - timedelta(days=espera[q])
        for k in range(c["check_days"], -1, -1):
            dia = ultimo - timedelta(days=k)
            motivo = dudar(s, q, dia, c)
            if motivo:
                # el dato dudoso de uno no puede servir para deducir otro: se deduce con lo ya limpio
                ded, mar = deducir(limpio, q, dia, c)
                limpio[q].pop(dia, None)
                if ded is not None:
                    limpio[q][dia] = ded
                    deducidos.setdefault(q, set()).add(dia)
                if k < c["report_days"]:
                    dudas.append((q, dia, motivo, s[q].get(dia), ded, mar))
    o = reparto(limpio, hoy, c)
    if o is None:
        return None
    dias = c["change_days"]
    antes = reparto(limpio, hoy - timedelta(days=dias), c)
    cam, cam_t = cambio(o, antes, dias, hoy - timedelta(days=dias), c) if antes else (None, None)
    tot = o["total"]
    usa = lambda q: any(hoy - timedelta(days=int(k)) in deducidos.get(q, ()) for k in c["travel"][q][o["level"]])  # noqa: E731
    dd = lambda q: llegada(q, "corrientes", s["h_corrientes"][hoy], c)  # noqa: E731

    def lado(k):
        a, b = o[k] - o["m_" + k], o[k] + o["m_" + k]
        return {"m3s": redondo(o[k]), "margin_m3s": redondo(o["m_" + k]), "pct": round(100 * o[k] / tot), "pct_range": [round(100 * max(0, a) / tot), min(100, round(100 * b / tot))]}

    partes = [{"id": "paraguay", "name": "Río Paraguay", "m3s": redondo(o["paraguay"]), "margin_m3s": redondo(o["m_paraguay"]), "days": c["travel"]["paraguay_days"], "deduced": not o["formosa"]}]
    if "resto" in o:
        partes += [{"id": "itaipu", "name": "Itaipú", "m3s": redondo(o["itaipu"]), "margin_m3s": redondo(o["m_itaipu"]), "days": dd("itaipu"), "deduced": usa("itaipu")},
                   {"id": "iguazu", "name": "Río Iguazú", "m3s": redondo(o["iguazu"]), "margin_m3s": redondo(o["m_iguazu"]), "days": dd("iguazu"), "deduced": usa("iguazu")},
                   {"id": "resto_parana", "name": "Otros ríos y lluvias entre Itaipú y Corrientes", "m3s": redondo(o["resto"]), "margin_m3s": redondo(o["m_resto"]), "days": dd("yacyreta"), "deduced": True}]
    detalle = (f"Margen: {_n(o['m_total'])} m³/s más o menos en el total, {_n(o['m_parana'])} en el Paraná y {_n(o['m_paraguay'])} en el Paraguay. "
               "El agua que pasa por Corrientes no se mide todos los días: se calcula con la altura. Yacyretá, Itaipú y el Iguazú salen de sus represas; el Paraguay, de la altura en Formosa. "
               "El margen quiere decir que, en otros años, 8 de cada 10 veces cayó ahí adentro lo que decían los puestos del Paraná en Itatí y del Paraguay en Puerto Bermejo, que no usamos.")
    if not o["closes"]:
        detalle += f" Hoy la suma de los ríos y la altura de Corrientes se separan {_n(o['gap'])} m³/s, más que otras veces: por eso el margen es más ancho."
    return {"date": hoy.isoformat(), "total": {"m3s": redondo(tot), "margin_m3s": redondo(o["m_total"])}, "paraguay": lado("paraguay"), "parana": lado("parana"),
            "parts": sorted(partes, key=lambda p: -p["m3s"]), "change": cam, "closes": o["closes"], "gap_m3s": None if o["gap"] is None else redondo(o["gap"]),
            "doubtful": [{"id": q, "name": NOMBRE[q], "date": d.isoformat(), "reason": mo, "published_m3s": None if p is None else round(p), "deduced_m3s": None if x is None else redondo(x),
                          "margin_m3s": None if x is None else redondo(mm), "text": _duda(q, d, mo, p, x, mm)} for q, d, mo, p, x, mm in dudas],
            "text": _reparto_texto(o, dd("itaipu")), "change_text": cam_t, "detail": detalle}


def completar(d, hoy, maximo=2):
    """Huecos de hasta 2 días de la altura de Corrientes, con una recta."""
    d = dict(d)
    for k in range(1, 12):
        x = hoy - timedelta(days=k)
        if x not in d:
            a = next((x - timedelta(days=j) for j in range(1, maximo + 1) if x - timedelta(days=j) in d), None)
            b = next((x + timedelta(days=j) for j in range(1, maximo + 1) if x + timedelta(days=j) in d), None)
            if a and b:
                d[x] = d[a] + (d[b] - d[a]) * (x - a).days / (b - a).days
    return d


def seguro(series):
    """Para estado.py: un error de la contraprueba nunca frena la página."""
    try:
        return bloque(series)
    except Exception as e:
        print(f"Contraprueba: no se pudo calcular ({type(e).__name__}: {e})")
        return None


if __name__ == "__main__":
    ins = json.loads((ARCHIVO.parent / "insumos.json").read_text("utf-8"))
    print(json.dumps(bloque(ins["series"]), ensure_ascii=False, indent=1))
