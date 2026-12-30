"""Arma "Cómo llegamos a esta conclusión": cada causa con su probabilidad, la total, el margen, qué la haría fallar y cuán buenos son los datos.

Python puro, sin red. Reglas en REGLAS.md, "Cómo llegamos a esta conclusión". Queda en ciudad["fall"]["evidence"]["reasons"], o None:
{"claim", "total_pct", "total_text", "causes": [{"id", "dir", "text", "pct", "how", "days", "seasons", "this_flood_pct", "tag", "late"}], "margin_text", "if": [], "data": [{"name", "error_text"}], "unknown"}
pct None: no es una probabilidad; tag dice qué es: "Medido" o "Previsto". dir "sube": va en contra.
late: el agua de esa causa llega después de la fecha de la conclusión. No la explica: influye después.

Lee, si están: data/razones.json (causas), data/razones_lluvia.json (lluvia) y data/calidad_datos.json (datos de base). Lo que falta, no aparece.
  medida: {"others": {"days", "seasons", "pct", "pct_seasons"}, "this_flood": {"days", "pct"} o null}, y opcionales "usual": {"pct"} (cuántas veces pasa sin mirar la condición) y "cuts_tried"
  razones.json: {"causes": {"iguazu": {"days_ahead", "when": {"jump_pct", "from_m3s"}, …medida}, "yacyreta": {"days_ahead", "when": {"from_m3s", "drop_pct"}, …medida},
                            "paraguay": {"days_ahead", "when": {"rise_cm", "drop_cm"}, "cities": {"clorinda" | "asuncion" | "formosa": medida}}}}
  razones_lluvia.json: {"regions": [{"id": "lluvia_…", "name", "zones": [afluentes], "cities": [], "days": 3 | 7, "bands": [{"from_mm", "to_mm", "max_mm" o "times" y "plus_mm", …medida}]}]}
  calidad_datos.json: {"data": [{"name", "error_text", "cities": [] opcional}]}
La probabilidad total sale de data/acuerdo.json y la de Itaipú de data/evidencia.json: ya estaban medidas.
"""
from __future__ import annotations

import json
import math
from datetime import date, timedelta
from pathlib import Path

import acuerdo
import contraprueba as cp
import evidencia as ev
from reglas import REGLAS
from textos import CIUDADES

CARPETA = Path(__file__).resolve().parent.parent / "data"
R, C = REGLAS["razones"], REGLAS["certeza"]
VIEJO = REGLAS["acuerdo"]["dato_maximo_dias"]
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
    """{'pct', 'how', 'days', 'seasons', 'this_flood_pct'} o None. Vale el número más bajo; esta crecida cuenta si tiene bastantes días."""
    o, e = (x or {}).get("others") or {}, (x or {}).get("this_flood") or {}
    n = [o.get("pct"), o.get("pct_seasons")]
    if None in n or not o.get("days") or (o.get("seasons") or 0) < C["temporadas_para_mostrar"]:
        return None
    otros, esta = min(n), e.get("pct")
    vale = esta is not None and e.get("days", 0) >= C["dias_minimos_esta_crecida"]
    t = f"Otros años: {otros} de 100 ({o['days']} días, {o['seasons']} temporadas)."
    if vale:
        t += f" Esta crecida: {esta} ({e['days']} días)."
    elif e.get("days"):
        t += f" Esta crecida: solo {e['days']} días así, no alcanza para medirlo."
    pct = min([otros] + ([esta] if vale else []))
    if (u := (x.get("usual") or {}).get("pct")) is not None:
        t += f" Sin mirar esto: {u}" + (", así que agrega poco." if pct - u < R["aporte_minimo_pct"] else ".")
    if o["seasons"] < C["temporadas_minimas"]:
        t += " Son pocas temporadas."
    if (x.get("cuts_tried") or 1) > 1:
        t += f" Probamos {x['cuts_tried']} cortes distintos."
    if pct > C["maximo_pct"]:
        t += f" Nunca ponemos más de {C['maximo_pct']} %."
    return {"pct": math.floor(min(pct, C["maximo_pct"])), "how": t, "days": o["days"], "seasons": o["seasons"], "this_flood_pct": esta if vale else None}


def dicho(i, sentido, texto, como, tag):
    """Algo que se midió o que se espera, sin probabilidad."""
    return {"id": i, "dir": sentido, "text": texto, "pct": None, "how": como, "days": None, "seasons": None, "this_flood_pct": None, "tag": tag, "late": False}


def causa(i, sentido, texto, hoy_pasa, x, sale=None, llega=None):
    """Una causa, o None si no se midió o si acierta poco más que tirar una moneda. sale: el día del que habla. llega: (días de viaje, fecha de la conclusión)."""
    k = medida(x)
    if not k or k["pct"] < R["causa_minima_pct"]:
        return None
    tarde = bool(llega) and sale + timedelta(days=llega[0]) > llega[1]
    if tarde:
        hoy_pasa += f" Llegaría desde el {dm(sale + timedelta(days=llega[0]))}: no explica lo del {dm(llega[1])}."
    return {"id": i, "dir": sentido, "text": texto, **k, "how": f"{hoy_pasa} {k['how']}", "tag": None, "late": tarde}


def fresco(q, hoy):
    """El último día con dato, o None si es viejo."""
    f = max((d for d in q if d <= hoy), default=None)
    return f if f and (hoy - f).days <= VIEJO else None


def itaipu(med, viajes, dia):
    """Lo que ya se midió en los ríos de Brasil dice que soltaría menos. La condición la revisa evidencia.medido()."""
    v = (med or {}).get("itaipu_next")
    if not v:
        return None
    sale = date.fromisoformat(v["date"])
    return causa("itaipu", "baja", f"Itaipú soltaría menos agua: unos {miles(v['change_m3s'])} m³/s menos hacia el {dm(sale)}.",
                 "Los ríos de Brasil ya le traen menos.", json.loads(ev.ARCHIVO.read_text("utf-8"))["itaipu"], sale, (viajes("itaipu"), dia))


def iguazu(S, hoy, x, viajes, dia):
    q, c = ev.por_dia(S, ["q_andresito"]), x["when"]
    f = fresco(q, hoy)
    antes = q.get(f - timedelta(days=1)) if f else None
    if not antes or q[f] < antes * (1 + c["jump_pct"] / 100) or q[f] <= c["from_m3s"]:
        return None
    return causa("iguazu", "baja", f"El {dm(f + timedelta(days=x['days_ahead']))} el Iguazú traería menos agua que el {dm(f)}.",
                 f"El {dm(f)} saltó de {miles(antes)} a {miles(q[f])} m³/s en un día.", x, f + timedelta(days=x["days_ahead"]), (viajes("iguazu"), dia))


def yacyreta(S, hoy, x, viajes, dia):
    y, arriba, c = ev.por_dia(S, ["q_yacyreta_out"]), ev.por_dia(S, ["q_itaipu_out", "q_andresito"]), x["when"]
    f = fresco({d: 1 for d in y if d in arriba}, hoy)
    antes = arriba.get(f - timedelta(days=7)) if f else None
    if not antes or y[f] <= c["from_m3s"] or arriba[f] > antes * (1 - c["drop_pct"] / 100):
        return None
    return causa("yacyreta", "baja", f"El {dm(f + timedelta(days=x['days_ahead']))} Yacyretá soltaría menos agua que el {dm(f)}.",
                 f"El {dm(f)} soltó {miles(y[f])} m³/s; Itaipú y el Iguazú le mandan {round(100 * (1 - arriba[f] / antes))} % menos que 7 días antes.", x, f + timedelta(days=x["days_ahead"]), (viajes("yacyreta"), dia))


def paraguay_frena(S, hoy, puerto, x):
    """(cm que subió en 7 días en el puerto, cm que bajó en 4 en Concepción), si hoy se cumple la condición."""
    a, b, c = ev.por_dia(S, ["h_" + puerto]), ev.por_dia(S, ["h_concepcion"]), x["when"]
    f = fresco({d: 1 for d in a if d in b}, hoy)
    if not f or f - timedelta(days=7) not in a or f - timedelta(days=4) not in b:
        return None
    sube, baja = round((a[f] - a[f - timedelta(days=7)]) * 100), round((b[f - timedelta(days=4)] - b[f]) * 100)
    return (sube, baja) if sube >= c["rise_cm"] and baja >= c["drop_cm"] else None


def paraguay(S, hoy, x, viajes, dia):
    p = paraguay_frena(S, hoy, "clorinda", x)
    return p and causa("paraguay", "sube", f"El Paraguay todavía sube, pero en los próximos {x['days_ahead']} días subiría menos que en los últimos 7.",
                       f"Frena la bajada: subió {p[0]} cm en 7 días en Clorinda. Más arriba, en Concepción, ya bajó {p[1]} cm en 4.", x["cities"].get("clorinda"))


def esperada(base, zonas, dias):
    """(mm previstos, mm normales o None) en esas zonas, promedio por superficie. None si falta alguna o si solo está Open-Meteo, que no se midió."""
    tri, ctl = {t["id"]: t for t in base["tributaries"]}, (base.get("rain_check") or {}).get("zones", {})
    x = [(tri[i]["area_km2"], (ctl.get("iguazu_afluente" if i == "iguazu" else i) or {}).get(str(dias)), (tri[i].get("next7") or {}).get("normal_mm") if dias == 7 else None) for i in zonas]
    if not x or any(not v or v["best_mm"] is None or set(v["best_by"]) == {"open_meteo"} for _, v, _ in x):
        return None
    km2 = sum(a for a, _, _ in x)
    return sum(a * v["best_mm"] for a, v, _ in x) / km2, None if any(n is None for _, _, n in x) else sum(a * n for a, _, n in x) / km2


def lluvia(z, base):
    """'No llovería más de X mm', con la previsión de hoy de los servicios que se midieron (la NOAA y el europeo). Si se espera más que lo normal, va en contra."""
    r = esperada(base, z["zones"], z["days"])
    if not r:
        return None
    mm, normal = r
    b = next((b for b in z["bands"] if b["from_mm"] <= mm < b["to_mm"]), None)
    if not b:
        return None
    tope = b["max_mm"] if b.get("max_mm") is not None else mm * b["times"] + b["plus_mm"]
    de = R["lluvia_de_a_mm"]
    contra = bool(normal) and mm >= REGLAS["lluvia_comparada"]["mucha"] * normal
    return causa(z["id"], "sube" if contra else "lluvia", f"En {z['name']} no llovería más de {de * math.ceil(round(tope / de, 6))} mm en {z['days']} días.",
                 f"Se esperan unos {round(mm)} mm" + (f"; lo normal son {round(normal)}" if normal else "") + ("." if not contra else ": más que lo normal, y frena la bajada."), b)


def en_contra(ciudad, prueba, hay, h_ctes):
    """Lo que va en contra y no salió ya con su probabilidad (hay: causas y zonas que salieron): el Paraguay si sube, y la lluvia de más cerca si es más que lo normal."""
    out, py = [], next((r for r in prueba["rivers"] if r["id"] == "paraguay" and r["trend"] == "más"), None)
    if py and "paraguay" not in hay:
        out.append(dicho("paraguay", "sube", f"El Paraguay todavía sube: {round((py['to']['value'] - py['from']['value']) * 100)} cm en 7 días en Clorinda.", "Hace que el Paraná baje más despacio.", "Medido"))
    c = (prueba["rain"] or {}).get("nearby")
    if c and c["mm"] >= REGLAS["lluvia_comparada"]["mucha"] * c["normal_mm"] and "iguazu" not in hay:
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


def llueve(ciudad, base):
    return [intentar(lluvia, z, base) for z in leer("razones_lluvia.json").get("regions") or [] if ciudad in (z.get("cities") or [])]


def datos(ciudad):
    return [{"name": d["name"], "error_text": d["error_text"]} for d in leer("calidad_datos.json").get("data") or [] if d.get("name") and d.get("error_text") and ciudad in d.get("cities", [ciudad])]


def si_pasa(ciudad, si):
    """Qué cambiaría la conclusión."""
    out = []
    if si:
        dice = lambda cm: "casi igual que hoy" if ev.de5(cm) == 0 else f"unos {ev.de5(cm)} cm más {'bajo' if cm < 0 else 'alto'} que hoy"  # noqa: E731
        out = [f"Si no llueve nada más, ese día estaría {dice(si['none_cm'])}.", f"Si llueve el doble de lo previsto, {dice(si['double_cm'])}." + ("" if si["double_sure"] else " Es menos que el margen: bajaría poco o nada.")]
    k = json.loads(acuerdo.ARCHIVO.read_text("utf-8"))["rivers"][ciudad]["only_level"]
    if k["seasons"] >= C["temporadas_para_mostrar"]:
        out.append(f"Si volviera a venir más agua de Itaipú y del Iguazú, ya no lo diríamos: así bajó solo {min(k['pct'], k['pct_seasons'])} de cada 100 veces.")
    return out


def parana(ciudad, S, base, prueba, puntos, h_hoy, hoy, h_ctes):
    x = json.loads(acuerdo.ARCHIVO.read_text("utf-8"))["rivers"][ciudad]
    k, dia, a = medida({"others": x["both"], "this_flood": x["this_flood"], "usual": x["any"]}), date.fromisoformat(prueba["date"]), leer("razones.json").get("causes") or {}
    if not k:
        return None
    viajes = lambda n: cp.llegada(n, ciudad, h_ctes)[0]  # noqa: E731
    causas = [intentar(itaipu, prueba["measured"], viajes, dia)]
    # el Paraguay desemboca más abajo de Itatí: ahí no le llega
    causas += [intentar(f, S, hoy, a[n], viajes, dia) for n, f in (("iguazu", iguazu), ("yacyreta", yacyreta), ("paraguay", paraguay)) if a.get(n) and not (n == "paraguay" and ciudad == "itati")]
    causas += llueve(ciudad, base)
    causas = [c for c in causas if c]
    if not any(c["dir"] != "sube" for c in causas):
        return None
    zonas = {i for z in leer("razones_lluvia.json").get("regions") or [] if any(c["id"] == z.get("id") for c in causas) for i in z["zones"]}
    causas += en_contra(ciudad, prueba, zonas | {c["id"] for c in causas if c["id"] == "paraguay"}, h_ctes)
    p = next((p for p in puntos if p["date"] == prueba["date"]), None)
    margen = None
    if p and p.get("pct"):
        margen = f"Para el {dm(dia)} calculamos unos {metros(p['level_m'])} m, pero puede ser entre {metros(p['low_m'])} y {metros(p['high_m'])}. Acertó {p['pct']} de cada 100 veces."
        if p["high_m"] >= h_hoy:
            margen += f" Hoy tiene {metros(h_hoy)}: podría no bajar."
    return {"claim": f"El {dm(dia)} el río estaría más bajo que hoy.", "total_pct": k["pct"],
            "total_text": "No es el promedio de las causas: es cuántas veces bajó el río cuando nuestras dos cuentas decían que bajaba. " + k["how"].replace("Sin mirar esto:", "Con el río alto, sin mirar nada más:") + f" Por eso el recuadro dice {k['pct'] // 10} de 10.",
            "causes": causas, "margin_text": margen, "if": si_pasa(ciudad, prueba["if_rain"]), "data": datos(ciudad), "unknown": prueba["unknown"]}


def rio_paraguay(ciudad, S, base, prueba, hoy):
    """Donde el río todavía sube no se dice que baja: se dice que subiría menos, si se midió y se cumplió bastante."""
    x = (leer("razones.json").get("causes") or {}).get("paraguay") or {}
    k = medida((x.get("cities") or {}).get(ciudad))
    p = paraguay_frena(S, hoy, ciudad, x) if k and k["pct"] >= 10 * REGLAS["frase"]["segura_desde"] else None
    if not p:
        return None
    n = x["days_ahead"]
    arriba = dicho("paraguay", "baja", f"En Concepción, río arriba, el Paraguay ya bajó {p[1]} cm en 4 días.", f"En {CIUDADES[ciudad]} subió {p[0]} cm en 7 días.", "Medido")
    lluvias = [c for c in llueve(ciudad, base) if c]
    return {"claim": f"En los próximos {n} días el río subiría menos que en los últimos 7.", "total_pct": k["pct"],
            "total_text": ("No es el promedio de las causas: es" if lluvias else "Es") + " cuántas veces subió menos en días parecidos. " + k["how"], "causes": [arriba] + lluvias,
            "margin_text": None if prueba["number_ok"] else "Decimos que subiría menos, no cuánto: en esta crecida la altura que calculamos no es confiable después del tercer día.",
            "if": [], "data": datos(ciudad), "unknown": f"No sabemos qué día empezaría a bajar en {CIUDADES[ciudad]}."}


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
