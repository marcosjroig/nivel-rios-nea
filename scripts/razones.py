"""Arma "Cómo llegamos a esta conclusión": cada causa con su probabilidad, la total, el margen, qué la haría fallar y cuán buenos son los datos.

Python puro, sin red. Reglas en REGLAS.md, "Cómo llegamos a esta conclusión". Queda en ciudad["fall"]["evidence"]["reasons"], o None:
{"claim", "total_pct", "total_text", "causes": [{"id", "dir", "text", "pct", "how", "days", "seasons", "this_flood_pct", "tag"}], "margin_text", "if": [], "data": [{"name", "error_text"}], "unknown"}
pct None: no es una probabilidad; tag dice qué es: "Medido" o "Previsto". dir "sube": va en contra.

Lee, si están: data/razones.json (ríos, medir_razones.py; se aplica con razones_rios.py), data/razones_lluvia.json (lluvia, medir_razones_lluvia.py) y
data/calidad_datos.json (errores de los datos, medir_calidad.py): {"sources": [{"id", "name", "error": {"mean" o null, "p80", "unit", "kind"} o null}]}. Lo que falta, no aparece. La probabilidad total sale de data/acuerdo.json.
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
from reglas import REGLAS
from textos import CIUDADES

CARPETA = Path(__file__).resolve().parent.parent / "data"
R, C = REGLAS["razones"], REGLAS["certeza"]
dm, metros = ev.dm, ev.metros
miles = lambda v: ev.miles(round(v))  # noqa: E731


def leer(nombre):
    """El archivo, o {} si todavía no está o no se puede leer."""
    try:
        x = json.loads((CARPETA / nombre).read_text("utf-8"))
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
    return {"id": i, "dir": sentido, "text": texto, **k, "how": f"{hoy_pasa} {k['how']}", "tag": None} if k and k["pct"] >= R["causa_minima_pct"] else None


NOMBRE = {"itaipu": "De Itaipú", "yacyreta": "De Yacyretá", "iguazu": "Del Iguazú"}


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
            k = causa(i, "baja", f"{con} llegarían el {dm(desde + timedelta(days=c['days_ahead']))} unos {miles(-x['change_m3s'])} m³/s menos que {que}.", "Medido para Corrientes." if ciudad != "corrientes" else "", c)
            si += [k and {**k, "how": k["how"].strip()}]
        elif x["pct"] is not None:
            no.append(f"Si {con[0].lower() + con[1:]} llegará menos agua: con el río como hoy, pasó {x['pct']} de cada 100 veces.")
    return [k for k in si if k], no


def paraguay(hoy_rios, conf):
    x, c = hoy_rios.get("paraguay_clorinda"), (conf["causes"].get("paraguay") or {})
    if not x or x["state"] != "sube_menos":
        return None
    return causa("paraguay", "sube", f"El Paraguay todavía sube, pero en {c['days_ahead']} días subiría menos que en los últimos 7.",
                 f"Subió {x['rise_cm']} cm en 7 días en Clorinda. Más arriba, en Concepción, ya bajó {x['upstream_drop_cm']} cm.", c["cities"]["clorinda"])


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
    nombre = z["name"].split(" (")[0]
    if normal and mm >= REGLAS["lluvia_comparada"]["mucha"] * normal:
        i, t = z["id"] + "_mas", f"En {nombre} llovería más que lo normal."
        se_espera += tarde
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
    """Lo que va en contra y no salió ya con su probabilidad (hay: las que salieron): el Paraguay si sube, y la lluvia de más cerca si es más que lo normal."""
    out, py = [], next((r for r in prueba["rivers"] if r["id"] == "paraguay" and r["trend"] == "más"), None)
    if py and "paraguay" not in hay:
        out.append(dicho("paraguay", "sube", f"El Paraguay todavía sube: {round((py['to']['value'] - py['from']['value']) * 100)} cm en 7 días en Clorinda.", "Hace que el Paraná baje más despacio.", "Medido"))
    c = (prueba["rain"] or {}).get("nearby")
    if c and c["mm"] >= REGLAS["lluvia_comparada"]["mucha"] * c["normal_mm"] and not any(i.startswith("lluvia_iguazu") for i in hay):
        v = cp.llegada_lluvia("iguazu", ciudad, h_ctes)
        como = f"La del Iguazú tarda de {v[0]} a {v[1]} días en llegar." if v else "Está más cerca que el Alto Paraná: llega antes."
        out.append(dicho("lluvia_iguazu_misiones", "sube", f"Más lluvia que lo normal en el Iguazú y Misiones: {c['mm']} mm en 7 días (normal, {c['normal_mm']}).", como, "Previsto"))
    return out


def intentar(f, *a):
    """Una causa con el archivo mal escrito no se muestra, y no se lleva puestas a las demás."""
    try:
        return f(*a)
    except (KeyError, TypeError, ValueError, AttributeError) as e:
        print(f"Cómo llegamos a esta conclusión, {f.__name__}: se saltea ({type(e).__name__}: {e})")
        return None


def llega_tarde(z, ciudad, base, dia, h_ctes):
    """La lluvia tarda en verse en el río: la de los últimos días de la semana no explica lo que pasa antes."""
    v, desde = cp.llegada_lluvia("iguazu" if "iguazu" in z["zones"] else "alto_parana", ciudad, h_ctes), (base.get("rain_check") or {}).get("from")
    if not v or not desde:
        return ""
    primera, ultima = dia - timedelta(days=v[0] - 1), date.fromisoformat(desde) + timedelta(days=z["days"] - 1)
    return f" La que caiga desde el {dm(primera)} llegaría después del {dm(dia)}." if primera <= ultima else ""


def llueve(ciudad, base, dia=None, h_ctes=None):
    return [c for z in leer("razones_lluvia.json").get("regions") or [] if ciudad in (z.get("cities") or []) for c in intentar(lluvia, z, base, (dia and intentar(llega_tarde, z, ciudad, base, dia, h_ctes)) or "") or []]


def datos(ciudad):
    """Cuánto erran los datos que más pesan acá, en una línea cada uno. Es un error medido, no un porcentaje de confianza."""
    x, out = {d.get("id"): d for d in leer("calidad_datos.json").get("sources") or []}, []
    propios = ["h_concepcion"] if ciudad in ("asuncion", "clorinda", "formosa") else ["q_itaipu_out", "q_yacyreta_out"]
    for i in ["h_" + ciudad, *propios, "lluvia_medida"]:
        d = x.get(i)
        e = (d or {}).get("error") or {}
        if not d:
            continue
        v = next((v for v in (e.get("mean"), e.get("p80")) if v is not None), None)
        if v is None or e.get("kind") == "misma_lectura":
            t = "no hay otra lectura para comparar."
        else:
            n = f"{v:.0f}".replace(".", ",") + f" {e['unit']}" if v >= 1 else f"1 {e['unit']}"
            cuando = "en promedio" if e.get("mean") is not None else "8 de cada 10 días"
            cuando += " en un mes" if i == "lluvia_medida" else ""
            t = f"dos mediciones difieren {n} {cuando}." if e.get("kind") == "segunda_lectura" else f"error menor a {n}, {cuando}."
        out.append({"name": d["name"].split(" (")[0], "error_text": t})
    return out


def si_pasa(ciudad, prueba, total):
    """Qué cambiaría la conclusión. total: lo medido en data/razones.json para esta ciudad, o {}."""
    out, si, llu = [], prueba["if_rain"], (prueba["rain"] or {}).get("nearby")
    if si:
        dice = lambda cm: "casi igual que hoy" if ev.de5(cm) == 0 else f"unos {ev.de5(cm)} cm más {'bajo' if cm < 0 else 'alto'} que hoy"  # noqa: E731
        poco = " Es menos que el margen: bajaría poco o nada." if not si["double_sure"] and si["double_cm"] <= -REGLAS["acuerdo"]["baja_cm"] else ""
        out = [f"Si no llueve más, ese día estaría {dice(si['none_cm'])}.", f"Si llueve el doble de lo previsto, {dice(si['double_cm'])}.{poco}"]
    x = next((x for x in total.get("if_rain_misiones") or [] if llu and x["over_mm"] >= llu["mm"]), None)
    k = x and medida(x["more"])
    if k:
        out.append(f"Si en Misiones llueven más de {x['over_mm']} mm en 7 días: así bajó {k['pct']} de cada 100 veces.")
    a = json.loads(acuerdo.ARCHIVO.read_text("utf-8"))["rivers"][ciudad]["only_level"]
    if a["seasons"] >= C["temporadas_para_mostrar"]:
        out.append(f"Si vuelve a venir más agua de Itaipú y del Iguazú: así bajó solo {min(a['pct'], a['pct_seasons'])} de cada 100 veces.")
    return out


def parana(ciudad, S, base, prueba, puntos, h_hoy, hoy, h_ctes):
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
    causas = [c for c in causas + llueve(ciudad, base, dia, h_ctes) if c]
    if not any(c["dir"] != "sube" for c in causas):
        return None
    causas += en_contra(ciudad, prueba, {c["id"] for c in causas}, h_ctes)
    p, margen = next((p for p in puntos if p["date"] == prueba["date"]), None), None
    if p and p.get("pct"):
        margen = f"Para el {dm(dia)} calculamos {metros(p['level_m'])} m: puede ser entre {metros(p['low_m'])} y {metros(p['high_m'])}. Acertó {p['pct']} de cada 100 veces."
        if p["high_m"] >= h_hoy:
            margen += f" Hoy tiene {metros(h_hoy)}: podría no bajar."
    return {"claim": f"El {dm(dia)} el río estaría más bajo que hoy.", "total_pct": k["pct"],
            "total_text": "No es el promedio de las causas: es cuántas veces bajó el río cuando nuestras dos cuentas decían que bajaba. " + k["how"].replace("Sin mirar esto:", "Con el río alto, sin mirar nada más:") + f" Por eso el recuadro dice {k['pct'] // 10} de 10.",
            "causes": causas, "margin_text": margen, "if": si_pasa(ciudad, prueba, total), "data": intentar(datos, ciudad) or [], "unknown": " ".join([*no_se, *([prueba["unknown"].split(":")[0].replace("No sabemos cuánta", "Cuánta") + "."] if prueba["unknown"] else [])]) or None}


def rio_paraguay(ciudad, S, base, prueba, hoy):
    """Donde el río todavía sube no se dice que baja: se dice que subiría menos, si se midió y se cumplió bastante."""
    conf = leer("razones.json")
    c = (conf.get("causes") or {}).get("paraguay") or {}
    m = (c.get("cities") or {}).get(ciudad)
    k, x = medida(m), (intentar(razones_rios.causas, S, hoy, {"causes": {"paraguay": c}}) or {}).get("paraguay_" + ciudad) if m else None
    if not k or k["pct"] < 10 * REGLAS["frase"]["segura_desde"] or not x or x["state"] != "sube_menos":
        return None
    causas = [dicho("paraguay", "baja", f"En Concepción, río arriba, el Paraguay ya bajó {x['upstream_drop_cm']} cm.", f"En {CIUDADES[ciudad]} subió {x['rise_cm']} cm en 7 días.", "Medido")] + llueve(ciudad, base)
    alto, baja = m.get("high_river_next7_cm"), medida(m.get("falling_in_7"))
    margen = None
    if alto and baja:
        dice = lambda cm: f"{abs(cm)} cm {'menos' if cm < 0 else 'más'}"  # noqa: E731
        margen = f"No quiere decir que baje. En días así, con el río muy alto, 7 días después midió entre {dice(alto[0])} y {dice(alto[2])}, 8 de cada 10 veces. Bajó solo {baja['pct']} de cada 100."
    return {"claim": f"En los próximos {c['days_ahead']} días el río subiría menos que en los últimos 7.", "total_pct": k["pct"], "total_text": "Es cuántas veces subió menos en días parecidos. " + k["how"], "causes": causas,
            "margin_text": margen, "if": [], "data": intentar(datos, ciudad) or [], "unknown": f"Qué día empezaría a bajar en {CIUDADES[ciudad]}."}


def seguro(ciudad, S, base, prueba, puntos, h_ctes):
    """Para estado.py: un error de este bloque nunca frena la página. Sin ninguna causa no hay nada que explicar."""
    try:
        h = ev.por_dia(S, ["h_" + ciudad])
        if not prueba or not h:
            return None
        hoy = max(h)
        r = rio_paraguay(ciudad, S, base, prueba, hoy) if prueba["kind"] == "paraguay" else parana(ciudad, S, base, prueba, puntos, h[hoy], hoy, h_ctes)
        return r if r and r["causes"] else None
    except Exception as e:
        print(f"Cómo llegamos a esta conclusión, {ciudad}: no se pudo armar ({type(e).__name__}: {e})")
        return None
