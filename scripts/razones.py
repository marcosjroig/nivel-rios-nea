"""Arma "Cómo llegamos a esta conclusión": cada causa con su probabilidad, la total, el margen, qué la haría fallar y cuán buenos son los datos.

Python puro, sin red. Reglas en REGLAS.md, "Cómo llegamos a esta conclusión". Queda en ciudad["fall"]["evidence"]["reasons"], o None:
{"claim", "total_pct", "total_text", "total_how", "causes": [{"id", "dir", "text", "pct", "how", "days", "seasons", "this_flood_pct", "tag"}], "past": [{"id", "dir", "text", "how", "main"}],
 "margin_text", "margin_flood", "margin_how", "stop", "if": [], "if_how", "data": [{"name", "short", "error_text"}], "unknown", "unknown_how"}
A la vista van las frases cortas (text, short). Los "how", error_text y los past con main false aparecen al tocar "Ver cómo se calculó cada una".
past: lo que ya pasó, con su fecha y sin %; causes: lo que falta pasar. pct None: es una previsión que no se midió, y tag dice "Previsto". dir "sube": va en contra.

Lee, si están: data/razones.json (ríos, medir_razones.py; se aplica con razones_rios.py), data/razones_lluvia.json (lluvia, medir_razones_lluvia.py) y
data/calidad_datos.json (errores de los datos, medir_calidad.py): {"sources": [{"id", "name", "error_text"}]}. Lo que falta, no aparece. La probabilidad total sale de data/acuerdo.json.
"""
from __future__ import annotations

import json
import math
from datetime import date, timedelta
from pathlib import Path

import acuerdo
import contraprueba as cp
import evidencia as ev
import razones_rios
from certeza import ARCHIVO_PRUEBA, rango_en_esta_crecida
from lluvia import CLAVE, GRUPOS
from reglas import REGLAS
from textos import CIUDADES

HISTORIA = Path(__file__).resolve().parent.parent / "data"
CARPETA = Path(__file__).resolve().parent.parent / "data"
R, C = REGLAS["razones"], REGLAS["certeza"]
dm, metros = ev.dm, ev.metros
miles = lambda v: ev.miles(round(v))  # noqa: E731


CUENCA_PARAGUAY = ("asuncion", "clorinda", "formosa")


def leer(nombre, carpeta=None):
    """El archivo, o {} si todavía no está o no se puede leer."""
    try:
        x = json.loads(((carpeta or CARPETA) / nombre).read_text("utf-8"))
        return x if isinstance(x, dict) else {}
    except (OSError, ValueError):
        return {}


def medida(x):
    """{'pct', 'how', 'days', 'seasons', 'this_flood_pct'} o None. Vale el número más bajo; esta crecida cuenta si tiene bastantes días.
    x: {"others", "this_flood"} y, si se midió, "without_condition" (o "without"): cuánto pasa sin mirar la causa."""
    o, e, sin = (x or {}).get("others") or {}, (x or {}).get("this_flood") or {}, (x or {}).get("without_condition") or (x or {}).get("without") or {}
    bajo = lambda m: min(m["pct"], m["pct_seasons"])  # noqa: E731
    if None in (o.get("pct"), o.get("pct_seasons")) or not o.get("days") or (o.get("seasons") or 0) < R["temporadas_minimas"]:
        return None
    otros, esta = bajo(o), e.get("pct")
    vale = esta is not None and e.get("days", 0) >= C["dias_minimos_esta_crecida"]
    pct = min([otros] + ([esta] if vale else []))
    t = f"Otros años: {otros} de 100 ({o['days']} días, {'solo ' if o['seasons'] < C['temporadas_minimas'] else ''}{o['seasons']} temporadas)."
    if vale:
        t += f" Esta crecida: {esta} ({e['days']} días)."
    elif e.get("days"):
        t += f" Esta crecida: solo {e['days']} días así, no alcanza para medirlo."
    if sin.get("others"):
        igual, aca = bajo(sin["others"]), (sin.get("this_flood") or {}).get("pct") if vale else None
        t += f" Sin mirar esto: {igual}" + (f", y {aca} en esta" if aca is not None else "") + (", así que agrega poco." if pct - (aca if aca is not None and pct == esta else igual) < R["aporte_minimo_pct"] else ".")
    if pct > C["maximo_pct"]:
        t += f" Nunca ponemos más de {C['maximo_pct']} %."
    return {"pct": math.floor(min(pct, C["maximo_pct"])), "how": t, "days": o["days"], "seasons": o["seasons"], "this_flood_pct": esta if vale else None}


def dicho(i, sentido, texto, como, tag):
    """Algo que se midió o que se espera, sin probabilidad."""
    return {"id": i, "dir": sentido, "text": texto, "pct": None, "how": como, "days": None, "seasons": None, "this_flood_pct": None, "tag": tag}


def causa(i, sentido, texto, hoy_pasa, x):
    """Una causa, o None si no se midió o si acierta poco más que tirar una moneda."""
    k = medida(x)
    return {"id": i, "dir": sentido, "text": texto, **k, "how": f"{hoy_pasa} {k['how']}".strip(), "tag": None} if k and k["pct"] >= R["causa_minima_pct"] else None


NOMBRE = {"itaipu": "de Itaipú", "yacyreta": "de Yacyretá", "iguazu": "del Iguazú"}


def rios(S, hoy, conf, ciudad):
    """(a favor, lo que no se sabe) de Itaipú, Yacyretá y el Iguazú: el agua que estaría llegando a Corrientes ese día contra la que llega hoy.
    Si a los caudales todavía les falta el último día, se hace la cuenta parado en el día anterior, y se dice."""
    for desde in (hoy, hoy - timedelta(days=1)):
        r = razones_rios.causas(S, desde, conf)
        if any(k in r for k in NOMBRE):
            break
    si, no, que = [], [], "hoy" if desde == hoy else f"el {dm(desde)}"
    for i, con in NOMBRE.items():
        x, c = r.get(i), conf["causes"].get(i)
        if not x or not c:
            continue
        if x["state"] == "baja":
            k = causa(i, "baja", f"El {dm(desde + timedelta(days=c['days_ahead']))} llegaría menos agua {con} que {que}.", f"Unos {miles(-x['change_m3s'])} m³/s menos." + (" Medido para Corrientes." if ciudad != "corrientes" else ""), c)
            si += [k]
        elif x["pct"] is not None:
            no.append((con, x["pct"]))
    return [k for k in si if k], no


def paraguay(hoy_rios, conf):
    x, c = hoy_rios.get("paraguay_clorinda"), (conf["causes"].get("paraguay") or {})
    if not x or x["state"] != "sube_menos":
        return None
    return causa("paraguay", "sube", "El Paraguay todavía sube, pero subiría menos que la semana pasada.",
                 f"Los próximos {c['days_ahead']} días contra los últimos 7.", c["cities"]["clorinda"])


def esperada(base, zonas, dias):
    """(mm previstos, mm normales o None) en esas zonas, promedio por superficie. None si falta alguna o si solo está Open-Meteo, que no se midió."""
    tri, ctl = {t["id"]: t for t in base["tributaries"]}, (base.get("rain_check") or {}).get("zones", {})
    x = [(tri[i]["area_km2"], (ctl.get("iguazu_afluente" if i == "iguazu" else i) or {}).get(str(dias)), (tri[i].get("next7") or {}).get("normal_mm") if dias == 7 else None) for i in zonas]
    if not x or any(not v or v["best_mm"] is None or set(v["best_by"]) == {"open_meteo"} for _, v, _ in x):
        return None
    km2 = sum(a for a, _, _ in x)
    return sum(a * v["best_mm"] for a, v, _ in x) / km2, None if any(n is None for _, _, n in x) else sum(a * n for a, _, n in x) / km2


def lluvia(z, base, tarde=""):
    """Hasta dos causas de una región, con la previsión de hoy de los servicios que se midieron (la NOAA y el europeo): si se espera más que lo normal, y que no llovería más de X mm.
    tarde: qué parte de esa lluvia llega después de la fecha de la conclusión."""
    r = esperada(base, z["zones"], z["days"])
    if not r:
        return []
    (mm, normal), dias, out = r, z["days"], []
    se_espera = f"Se esperan {round(mm)} mm en {dias} días" + (f" (normal, {round(normal)})." if normal else ".")
    se_espera += tarde
    nombre = z["name"].split(" (")[0]
    if normal and mm >= REGLAS["lluvia_comparada"]["mucha"] * normal:
        i, t = z["id"] + "_mas", f"En {nombre} llovería más que lo normal."
        out.append(causa(i, "sube", t, se_espera, z.get("more")) or dicho(i, "sube", t, se_espera, "Previsto"))
    b = next((b for b in z["bands"] if b["from_mm"] <= mm < b["to_mm"]), None)
    if b:
        tope = b["max_mm"] if b.get("max_mm") is not None else mm * b["times"] + b["plus_mm"]
        de = R["lluvia_de_a_mm"]
        n, k = de * math.ceil(round(tope / de, 6)), medida(b)
        if out and out[0]["pct"] and k and k["pct"] >= R["causa_minima_pct"]:  # un solo renglón por región: el tope va en el detalle
            out[0]["how"] = out[0]["how"].replace(se_espera, f"{se_espera} No pasaría de {n} mm: {k['pct']} de 100.", 1)
        else:
            out.append(causa(z["id"], "lluvia", f"En {nombre} no llovería más de {n} mm en {dias} días.", se_espera if not out else "", b))
    return [{**c, "how": c["how"].strip()} for c in out if c]


def en_contra(ciudad, prueba, hay, h_ctes):
    """La lluvia prevista de más cerca, si es más que lo normal y no salió ya con su probabilidad (hay: las que salieron). Lo que el Paraguay ya subió está en ya_paso."""
    out = []
    c = (prueba["rain"] or {}).get("nearby")
    if c and c["mm"] >= REGLAS["lluvia_comparada"]["mucha"] * c["normal_mm"] and not any(i.startswith("lluvia_iguazu") for i in hay):
        v = cp.llegada_lluvia("iguazu", ciudad, h_ctes)
        como = f"La del Iguazú tarda de {v[0]} a {v[1]} días en llegar." if v else "Está más cerca que el Alto Paraná: llega antes."
        out.append(dicho("lluvia_iguazu_misiones", "sube", "En el Iguazú y Misiones llovería más que lo normal.", f"Se esperan {c['mm']} mm en 7 días (normal, {c['normal_mm']}). {como}", "Previsto"))
    return out


def cuanto(e):
    """El error de un dato, en una palabra: el mismo número que dice error_text. "" si no se midió."""
    v = e["mean"] if e.get("mean") is not None else e.get("p80")
    return f"{str(round(v, 1)).removesuffix('.0').replace('.', ',')} {e['unit']}" if v and e.get("kind") != "misma_lectura" else ""


def error_de(i):
    """El margen de un dato, corto, para poner al lado de un hecho. "" si no se midió."""
    d = next((d for d in leer("calidad_datos.json").get("sources") or [] if d.get("id") == i), {})
    v = cuanto(d.get("error") or {})
    return f" Margen del dato: {v}." if v else ""


def paso_rio(S, hoy, i, con, claves, dato, viaje):
    """Cuánta más o menos agua pasó el último día medido que 7 días antes."""
    q = ev.por_dia(S, claves)
    r = ev.cambio(q)
    if not r or (hoy - r[1]).days > REGLAS["acuerdo"]["dato_maximo_dias"]:
        return None
    a, b = q[r[0]], q[r[1]]
    igual = abs(b - a) < ev.R["cambio_pct"] / 100 * a or abs(b - a) < 100
    que = f"El {dm(r[1])} {con} " + ("casi lo mismo" if igual else f"{miles(abs(round(b, -2) - round(a, -2)))} m³/s {'menos' if b < a else 'más'}") + f" que el {dm(r[0])}"
    llega = viaje and f"entre el {dm(r[1] + timedelta(days=viaje[0]))} y el {dm(r[1] + timedelta(days=viaje[1]))}."
    ayer = q.get(r[1] - timedelta(days=1))
    que += ", pero ese día volvió a subir." if b < a and ayer and b - ayer >= max(500, .3 * ayer) else f": llegaría {llega}" if i == "itaipu" and llega else "."
    como = f"De {miles(a)} a {miles(b)} m³/s." + (f"{' Pasa por Itaipú y llegaría' if i == 'arriba' else ' Llegaría'} {llega}" if llega and i != "itaipu" else "")
    return {"id": i, "dir": "neutro" if igual else "baja" if b < a else "sube", "text": que,
            "how": como + error_de(dato)}


def paso_altura(S, hoy, i, puerto, nombre):
    h = ev.por_dia(S, ["h_" + puerto])
    r = ev.cambio(h)
    if not r or (hoy - r[1]).days > REGLAS["acuerdo"]["dato_maximo_dias"]:
        return None
    cm = round((h[r[1]] - h[r[0]]) * 100)
    que = "midió lo mismo" if cm == 0 else f"{'subió' if cm > 0 else 'bajó'} {abs(cm)} cm"
    return {"id": i, "dir": "neutro" if cm == 0 else "sube" if cm > 0 else "baja", "text": f"{nombre} {que} del {dm(r[0])} al {dm(r[1])}.", "how": (f"De {metros(h[r[0]])} a {metros(h[r[1]])} m." + error_de("h_" + puerto)).strip()}


def paso_concepcion(S, hoy):
    """La misma baja, desde el mismo día, que dice el resto de la página. Si no baja, lo que cambió en 7 días."""
    x = ev.baja_de_arriba(S, hoy)
    if not x:
        return paso_altura(S, hoy, "concepcion", "concepcion", "En Concepción, río arriba,")
    return {"id": "concepcion", "dir": "baja", "text": f"En Concepción, río arriba, el Paraguay ya bajó {x['cm']} cm desde el {dm(date.fromisoformat(x['since']))}.", "how": error_de("h_concepcion").strip()}


def paso_lluvia(cuenca, i, ids, nombre, viaje):
    """La lluvia que ya cayó. Que llovió es un hecho; cuánto llega al río, no: eso se aclara en la página."""
    x, c = cuenca.caida(ids), REGLAS["lluvia_comparada"]
    if not x or not x["normal_mm"]:
        return None
    k = x["mm"] / x["normal_mm"]
    faltan = (x["to"] - x["measured_to"]).days
    est = "" if faltan <= 0 else f" El {dm(x['to'])} es estimado, no medido." if faltan == 1 else f" Del {dm(x['measured_to'] + timedelta(days=1))} al {dm(x['to'])} es estimada, no medida."
    return {"id": i, "dir": "sube" if k >= c["mucha"] else "baja" if k <= c["poca"] else "lluvia", "text": f"En {nombre} cayeron {x['mm']} mm del {dm(x['from'])} al {dm(x['to'])} (normal, {x['normal_mm']}).",
            "how": (((f"Tarda de {viaje[0]} a {viaje[1]} días en notarse acá." if viaje[1] else f"Tarda {viaje[0]} días o más en notarse acá.") if viaje else "") + est + " Cuánta llega al río depende del suelo y de las represas.").strip()}


A_LA_VISTA = ("itaipu", "iguazu", "paraguay", "lluvia_alto_parana", "altura", "concepcion", "lluvia_paraguay_arriba")  # de "Ya pasó"; lo demás, detrás del botón


def paso_andes(S, hoy):
    """El Pilcomayo y el Bermejo: se deduce de su altura del día. Va solo si están los dos."""
    p, b = ev.deducido(S, hoy, "pilcomayo"), ev.deducido(S, hoy, "bermejo")
    if not p or not b:
        return None
    dia = dm(date.fromisoformat(min(p["date"], b["date"])))
    return {"id": "andes", "dir": "neutro", "text": f"El {dia} Pilcomayo y Bermejo traían {'poca agua: ' if p['poca'] and b['poca'] else ''}cerca de {p['m3s']} y {b['m3s']} m³/s (deducido, no medido).",
            "how": f"Sale de su altura: puede errar unos {p['error_m3s']} y {b['error_m3s']}. El Pilcomayo se mide en {p['place']}, lejos de su final: no se sabe cuánto llega."}


def ya_paso(ciudad, S, cuenca, hoy, h_ctes):
    """Los hechos, sin %: lo que soltaron las represas, lo que midieron los ríos y la lluvia que ya cayó."""
    if ciudad in CUENCA_PARAGUAY:
        x = [intentar(paso_altura, S, hoy, "altura", ciudad, f"En {CIUDADES[ciudad]} el río"), intentar(paso_concepcion, S, hoy),
             intentar(paso_lluvia, cuenca, "lluvia_paraguay_arriba", GRUPOS["paraguay_arriba"], "el Paraguay río arriba", None)]
    else:
        v = lambda k: intentar(cp.llegada, k, ciudad, h_ctes)  # noqa: E731
        w = lambda k: intentar(cp.llegada_lluvia, k, ciudad, h_ctes)  # noqa: E731
        van = [d for k, d in (intentar(ev.viajes, ciudad, h_ctes) or {}).items() if k in ev.A_ITAIPU]
        x = [intentar(paso_rio, S, hoy, "arriba", "los ríos que llegan a Itaipú trajeron", list(CLAVE.values()), "q_brasil", van and [min(d[0] for d in van), max(d[1] for d in van)]),
             intentar(paso_rio, S, hoy, "itaipu", "Itaipú soltó", ["q_itaipu_out"], "q_itaipu_out", v("itaipu")), intentar(paso_rio, S, hoy, "yacyreta", "Yacyretá soltó", ["q_yacyreta_out"], "q_yacyreta_out", v("yacyreta")),
             intentar(paso_rio, S, hoy, "iguazu", "el Iguazú trajo", ["q_andresito"], "q_andresito", v("iguazu")),
             intentar(paso_altura, S, hoy, "paraguay", "clorinda", "En Clorinda el Paraguay") if ciudad != "itati" else None, intentar(paso_andes, S, hoy) if ciudad != "itati" else None,
             intentar(paso_lluvia, cuenca, "lluvia_alto_parana", ev.ALTO_PARANA, "el Alto Paraná", [R["lluvia_arriba_itaipu_dias"], None]), intentar(paso_lluvia, cuenca, "lluvia_iguazu_misiones", ev.CERCA, "el Iguazú y Misiones", w("iguazu"))]
    x = [k for k in x if k]
    ver = [k["id"] for k in x if k["id"] in A_LA_VISTA]
    for k in x:  # lo que va en contra no se esconde: ocupa el lugar del último que no va en contra
        otro = next((i for i in reversed(ver) if next(y for y in x if y["id"] == i)["dir"] != "sube" and i != "itaipu"), None)
        if k["dir"] == "sube" and k["id"] not in ver and otro:
            ver[ver.index(otro)] = k["id"]
    return [{**k, "main": k["id"] in ver} for k in x]


def intentar(f, *a):
    """Una causa con el archivo mal escrito no se muestra, y no se lleva puestas a las demás."""
    try:
        return f(*a)
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        print(f"Cómo llegamos a esta conclusión, {f.__name__}: se saltea ({type(e).__name__}: {e})")
        return None


def llega_tarde(z, ciudad, base, dia, h_ctes):
    """La lluvia tarda en verse en el río: la de los últimos días de la semana no explica lo que pasa antes."""
    v, desde = cp.llegada_lluvia("iguazu", ciudad, h_ctes) if "iguazu" in z["zones"] else [R["lluvia_arriba_itaipu_dias"]], (base.get("rain_check") or {}).get("from")
    if not v or not desde:
        return ""
    primera, ultima = dia - timedelta(days=v[0] - 1), date.fromisoformat(desde) + timedelta(days=z["days"] - 1)
    return f" La que caiga desde el {dm(primera)} llegaría después del {dm(dia)}." if primera <= ultima else ""


def llueve(ciudad, base, dia=None, h_ctes=None):
    return [c for z in leer("razones_lluvia.json").get("regions") or [] if ciudad in (z.get("cities") or []) for c in intentar(lluvia, z, base, (dia and intentar(llega_tarde, z, ciudad, base, dia, h_ctes)) or "") or []]


DATO = {"itaipu": "q_itaipu_out", "yacyreta": "q_yacyreta_out", "iguazu": "q_andresito", "paraguay": "h_concepcion"}


def datos(ciudad, causas):
    """Cuánto erran los datos que sostienen la conclusión de esta ciudad: su altura y los de las causas a favor. Con las palabras del analista (error_text); nunca un porcentaje de confianza."""
    x = {d.get("id"): d for d in leer("calidad_datos.json").get("sources") or []}
    usa = ["h_" + ciudad] + (["h_concepcion"] if ciudad in CUENCA_PARAGUAY else []) + [DATO.get(c["id"], "lluvia_medida") for c in causas if c["dir"] != "sube"]
    def corto(d):
        e = d.get("error") or {}
        v = cuanto(e)
        return "sin otra medición para comparar" if not v else f"el error sería menor a {v}" if e.get("kind") == "techo" else f"difiere {v}" + (" en un mes" if d["id"] == "lluvia_medida" else "")
    return [{"name": x[i]["name"].split(" (")[0], "short": corto(x[i]), "error_text": x[i]["error_text"]} for i in dict.fromkeys(usa) if i in x]


def si_pasa(ciudad, prueba, total):
    """(dos frases como mucho, el detalle): qué cambiaría la conclusión. total: lo medido en data/razones.json para esta ciudad, o {}."""
    out, como, si, llu = [], [], prueba["if_rain"], (prueba["rain"] or {}).get("nearby")
    if si:
        dice = lambda cm: "casi igual que hoy" if ev.de5(cm) == 0 else f"unos {ev.de5(cm)} cm más {'bajo' if cm < 0 else 'alto'} que hoy"  # noqa: E731
        out.append(f"Si llueve el doble de lo previsto, {'igual' if si['double_sure'] else 'no sabemos si'} bajaría.")
        como += [f"Nuestra cuenta para ese día: si no llueve más, {dice(si['none_cm'])}; con la lluvia prevista, {dice(si['forecast_cm'])}; con el doble, {dice(si['double_cm'])}."]
    x = next((x for x in total.get("if_rain_misiones") or [] if llu and x["over_mm"] >= llu["mm"]), None)
    k = x and medida(x["more"])
    if k:
        como.append(f"Con más de {x['over_mm']} mm en 7 días en Misiones, bajó {k['pct']} de cada 100 veces.")
    a = json.loads(acuerdo.ARCHIVO.read_text("utf-8"))["rivers"][ciudad]["only_level"]
    if a["seasons"] >= C["temporadas_para_mostrar"]:
        out.append(f"Cuando volvió a venir más agua de Itaipú y del Iguazú, bajó solo {min(a['pct'], a['pct_seasons'])} de cada 100 veces.")
    return out, " ".join(como) or None


def no_sabemos(no_se, prueba):
    """(una frase, el detalle)."""
    x = [f"si {' y '.join(c for c, _ in no_se)} llegará menos agua"] if no_se else []
    como = [f"Con el río como hoy, {c} llegó menos agua {pct} de cada 100 veces." for c, pct in no_se]
    if prueba["unknown"]:
        x.append(prueba["unknown"].split(":")[0].removeprefix("No sabemos "))
        como.append("La cuenta de la altura no mira esos ríos.")
    return f"No sabemos {', ni '.join(x)}." if x else None, " ".join(como) or None


def mas_alto(ciudad, S, hoy):
    """Si hoy el río está más alto que en todas las temporadas anteriores de ese puerto, el % se midió con el río más bajo: se avisa al lado."""
    h, a = ev.por_dia(S, ["h_" + ciudad]), leer("alturas_historicas.json", HISTORIA)
    serie, ini = (a.get("levels") or {}).get(ciudad), date(hoy.year - (hoy.month < 7), 7, 1)
    antes = [x for x in serie[:(ini - date.fromisoformat(a["from"])).days] if x is not None] if serie else []
    return "Medido con el río más bajo que ahora." if h and antes and h[max(h)] > max(antes) else None


def sin_repetir(cortos, r):
    """Los renglones cortos de arriba, sin lo que la sección ya dice. Lo que va en contra no se saca nunca."""
    out = []
    for s in cortos if r else ():
        if s["id"] == "a_favor" and any(x["id"] == "concepcion" for x in r["past"]):
            continue
        cola = s["text"].partition("Si llueve el doble, ")[2] if s["id"] == "lluvia" and any(x["id"] == "lluvia_alto_parana" for x in r["causes"]) else ""
        out.append({**s, "text": f"si llueve el doble de lo previsto, {cola}"} if cola else s)
    return out if r else cortos


def en_esta_crecida(ciudad):
    pct = rango_en_esta_crecida(ciudad)
    return None if pct is None else f"En esta crecida, a 7 días, el rango de la curva acertó {pct} de cada 100 veces."


def corrido(ciudad):
    """Si en esta crecida la cuenta se quedó corta a 10 días, cuánto en promedio."""
    try:
        cm = json.loads(ARCHIVO_PRUEBA.read_text("utf-8"))["cities"][ciudad]["groups"]["this_flood"]["typical"]["10"]["bias_cm"]
    except (OSError, KeyError, TypeError, ValueError):
        return ""
    return f" En esta crecida, a 10 días, el río quedó en promedio {-cm} cm más alto que lo calculado." if cm <= -REGLAS["acuerdo"]["baja_cm"] else ""


def deja_de_subir(S, hoy, ciudad, conf):
    """Cuándo dejaría de subir, contado desde el máximo de Concepción. Dejar de subir no es bajar. Con menos de 8 temporadas, sin %."""
    x = razones_rios.deja_de_subir(S, hoy, ciudad, conf) if conf.get("stop_rising") else None
    if not x or x["to"] <= hoy.isoformat():
        return None
    f = lambda k: dm(date.fromisoformat(x[k]))  # noqa: E731
    otra = conf["stop_rising"]["cities"][ciudad]["rose_again_later"]
    como = f"Contado desde el máximo de Concepción, {metros(x['upstream_peak_m'])} m el {f('upstream_peak')}. Son {x['cases']} casos en {x['seasons']} temporadas." + (f" En {otra} volvió a subir después." if otra else "") + " Dejar de subir no es bajar."
    aviso = "Concepción nunca estuvo tan alto en los casos medidos: puede ser más tarde." if x["above_tested"] else "Dejar de subir no quiere decir que baje."
    return {"dir": "neutro", "text": f"Dejaría de subir, al menos por un tiempo, entre el {f('from')} y el {f('to')}.", "pct": x["pct"] and math.floor(min(x["pct"], C["maximo_pct"])), "tag": None if x["pct"] else f"Solo {x['cases']} casos", "how": como, "warning": aviso}


def parana(ciudad, S, cuenca, base, prueba, puntos, h_hoy, hoy, h_ctes):
    x, conf, dia = json.loads(acuerdo.ARCHIVO.read_text("utf-8"))["rivers"][ciudad], leer("razones.json"), date.fromisoformat(prueba["date"])
    total = ((conf.get("total") or {}).get("rivers") or {}).get(ciudad) or {}
    k = medida({"others": x["both"], "this_flood": x["this_flood"], "without_condition": total.get("any") or {"others": x["any"]}})
    if not k:
        return None
    causas, no_se = [], []
    if conf.get("causes"):
        r = intentar(razones_rios.causas, S, hoy, conf) or {}
        causas, no_se = intentar(rios, S, hoy, conf, ciudad) or ([], [])
        causas += [intentar(paraguay, r, conf)] if ciudad != "itati" else []  # el Paraguay desemboca más abajo de Itatí: ahí no le llega
        if mas_alto("clorinda", S, hoy):  # ese % se midió en Clorinda: mismo aviso que allá
            causas = [{**c, "text": c["text"][:-1] + " (medido con el río más bajo)."} if c and c["id"] == "paraguay" else c for c in causas]
    causas = [c for c in causas + llueve(ciudad, base, dia, h_ctes) if c]
    if not any(c["dir"] != "sube" for c in causas):
        return None
    causas += en_contra(ciudad, prueba, {c["id"] for c in causas}, h_ctes)
    p, margen, como = next((p for p in puntos if p["date"] == prueba["date"]), None), None, None
    if p and p.get("pct"):
        margen = f"Para el {dm(dia)} calculamos {metros(p['level_m'])} m, pero puede ser entre {metros(p['low_m'])} y {metros(p['high_m'])}" + (": podría no bajar." if p["high_m"] >= h_hoy else ".")
        como = f"Hoy tiene {metros(h_hoy)}. El rango busca acertar 8 de cada 10 veces." + corrido(ciudad)
    (si, si_como), (no, no_como) = si_pasa(ciudad, prueba, total), no_sabemos(no_se, prueba)
    return {"claim": f"El {dm(dia)} el río estaría más bajo que hoy.", "total_pct": k["pct"], "total_text": f"En casos parecidos, el río bajó {k['pct']} de cada 100 veces. No es un promedio de las causas.",
            "total_warning": mas_alto(ciudad, S, hoy), "total_how": "Casos parecidos: el río alto y nuestras dos cuentas diciendo que baja. " + k["how"].replace("Sin mirar esto:", "Con el río alto, sin mirar nada más:") + f" Por eso el recuadro dice {k['pct'] // 10} de 10.",
            "past": ya_paso(ciudad, S, cuenca, hoy, h_ctes), "causes": causas, "margin_text": margen, "margin_flood": en_esta_crecida(ciudad) if margen else None, "margin_how": como, "stop": None, "if": si, "if_how": si_como, "data": intentar(datos, ciudad, causas) or [], "unknown": no, "unknown_how": no_como}


def rio_paraguay(ciudad, S, cuenca, base, prueba, hoy, puntos=()):
    """Donde el río todavía sube no se dice que baja: se dice que subiría menos, si se midió y se cumplió bastante."""
    conf = leer("razones.json")
    c = (conf.get("causes") or {}).get("paraguay") or {}
    m = (c.get("cities") or {}).get(ciudad)
    k, x = medida(m), (intentar(razones_rios.causas, S, hoy, {"causes": {"paraguay": c}}) or {}).get("paraguay_" + ciudad) if m else None
    if not k or k["pct"] < 10 * REGLAS["frase"]["segura_desde"] or not x or x["state"] != "sube_menos":
        return None
    causas, para = llueve(ciudad, base), intentar(deja_de_subir, S, hoy, ciudad, conf)
    alto, baja = m.get("high_river_next7_cm"), medida(m.get("falling_in_7"))
    margen = como = None
    if alto and baja:
        dice = lambda cm: f"{abs(cm)} cm {'menos' if cm < 0 else 'más'}"  # noqa: E731
        margen = f"No quiere decir que baje: en 7 días puede medir entre {dice(alto[0])} y {dice(alto[2])} que hoy."
        dia, h = (hoy + timedelta(days=c["days_ahead"])).isoformat(), ev.por_dia(S, ["h_" + ciudad])[hoy]
        curva = next((round((p["level_m"] - h) * 100) for p in puntos if p["date"] == dia), None)
        if curva is not None and not alto[0] <= curva <= alto[2]:  # dos cuentas que no coinciden: se dicen las dos, nunca solo la más baja
            margen = f"Hasta {dice(alto[2])} según crecidas parecidas, {dice(curva)} según nuestra curva: preparate para la más alta."
        como = f"{'Las dos cuentas no coinciden y no sabemos cuál acierta. En las crecidas parecidas fue así' if margen.startswith('Hasta') else 'Así fue'} 8 de cada 10 veces, en días así y con el río muy alto. Bajó solo {baja['pct']} de cada 100 veces."
    return {"claim": f"En los próximos {c['days_ahead']} días el río subiría menos que en los últimos 7.", "total_pct": k["pct"], "total_text": f"En días parecidos, subió menos {k['pct']} de cada 100 veces. No es un promedio de las causas.",
            "total_warning": mas_alto(ciudad, S, hoy), "total_how": k["how"], "past": ya_paso(ciudad, S, cuenca, hoy, None), "causes": causas,
            "margin_text": margen, "margin_flood": en_esta_crecida(ciudad) if margen else None, "margin_how": como, "stop": para, "if": [], "if_how": None, "data": intentar(datos, ciudad, causas) or [], "unknown": None if para else f"No sabemos qué día empezaría a bajar en {CIUDADES[ciudad]}.", "unknown_how": None}


def seguro(ciudad, S, cuenca, base, prueba, puntos, h_ctes):
    """Para estado.py: un error de este bloque nunca frena la página. Sin ninguna causa no hay nada que explicar."""
    try:
        h = ev.por_dia(S, ["h_" + ciudad])
        if not prueba or not h:
            return None
        hoy = max(h)
        r = rio_paraguay(ciudad, S, cuenca, base, prueba, hoy, puntos) if prueba["kind"] == "paraguay" else parana(ciudad, S, cuenca, base, prueba, puntos, h[hoy], hoy, h_ctes)
        return r if r and (r["causes"] or r["past"]) else None
    except Exception as e:
        print(f"Cómo llegamos a esta conclusión, {ciudad}: no se pudo armar ({type(e).__name__}: {e})")
        return None
