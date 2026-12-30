"""Las pruebas de "¿Por qué bajaría?": qué está medido, qué va en contra, cuánto depende de la lluvia que falta caer y qué dice el INA.

Python puro, sin red. Los aciertos salen de data/evidencia.json (scripts/medir_evidencia.py). Reglas en REGLAS.md, "¿Por qué bajaría? Las pruebas".

Lo que devuelve bloque(), y queda en ciudad["fall"]["evidence"]. Corrientes, Paso de la Patria e Itatí, solo si las dos cuentas dicen que baja (acuerdo.py); si no, None:
{
  "kind": "baja", "date": "2027-01-08", "days": 10,
  "lines": [{"id": "medido" | "en_contra" | "lluvia" | "ina", "tone": "baja" | "sube" | "neutro", "text": "…"}],    lo que va a la vista, en este orden. Falta la que no tiene dato
  "rivers": [{"id", "name", "place", "trend": "menos" | "más" | "igual" | null, "from": {"date", "value"}, "to": {"date", "value"}, "unit": "m³/s" | "m",
              "arrives": ["2027-01-01", "2027-01-05"] o null, "measured": true, "note": "…" o null}],                 cambio en 7 días. arrives: cuándo llega acá el agua del último día medido
  "measured": {"last": "2026-12-28", "all_until": "2027-01-01", "some_until": "2027-01-05", "itaipu_next": {"date", "change_m3s", "margin_m3s", "of_10"} o null, "text"},
  "if_rain":  {"none_cm": -62, "forecast_cm": -33, "double_cm": -12, "double_sure": false, "text"},     cambio contra hoy en "date" sin una gota, con la lluvia prevista y con el doble
  "rain":     {"mm", "normal_mm", "days": 7, "of_10", "seasons", "text", "double_of_10", "double_text", "nearby_text", "later_text"} o null,
  "ina":      {"issued_at", "city": "corrientes", "agrees": true, "points": [{"date", "ina_m", "low_m", "high_m", "own_m", "diff_cm"}], "text"} o null,
  "unknown":  "…" o null                                                            lo que no se sabe
}
Los dos tipos llevan además lo que va pegado a la curva, y "lines" queda para "Ver las pruebas":
  "title": "¿Por qué bajaría?" | "¿Por qué sigue subiendo?" | "¿Qué pasa con el río?"
  "reasons": lo arma scripts/razones.py
  "short": [{"id", "dir": "baja" | "sube" | "lluvia" | "ina", "head": "Ya medido", "text": "…"}]    se muestra "head: text", 100 caracteres o menos entre los dos

Asunción, Clorinda y Formosa: {"kind": "paraguay", "lines": […], "number_ok": false, "number_text": "…" o null}.
  number_ok false: la cuenta viene diciendo de más o acertó menos de la mitad de las veces a 7 días en esta crecida. La altura de la curva después del tercer día no es confiable.
"""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import alto_parana
import contraprueba as cp
import motor as m
from reglas import REGLAS
from textos import CIUDADES

DEDUCIDO = Path(__file__).resolve().parent.parent / "data" / "bermejo_pilcomayo.json"
ARCHIVO = Path(__file__).resolve().parent.parent / "data" / "evidencia.json"
R = REGLAS["evidencia"]
ALTO_PARANA = ("paranaiba", "grande", "tiete", "paranapanema", "ivai_piquiri")  # los afluentes que pasan por Itaipú
CERCA = ("iguazu", "misiones")
# id, nombre, dónde se mide, series que se suman, si es una represa
RIOS = [("itaipu", "Itaipú", "lo que suelta la represa", ["q_itaipu_out"], True), ("iguazu", "Iguazú", "Andresito", ["q_andresito"], False),
        ("porto_primavera", "Paraná de más arriba", "represa Porto Primavera", ["q_af_porto_primavera"], True), ("paranapanema", "Paranapanema", "represa Rosana", ["q_af_paranapanema"], True),
        ("ivai", "Ivaí", "último puesto", ["q_ivai"], False), ("piquiri", "Piquirí", "último puesto", ["q_piquiri"], False),
        ("sur", "Ríos de Mato Grosso do Sul", "Ivinhema, Amambai e Iguatemi", ["q_ivinhema", "q_amambai", "q_iguatemi"], False), ("paranaiba", "Paranaíba", "represa São Simão", ["q_af_paranaiba"], True)]
A_ITAIPU = ("porto_primavera", "paranapanema", "ivai", "piquiri", "sur")  # los que llegan directo: el Paranaíba ya viene adentro de Porto Primavera
dm = lambda d: f"{d.day}/{d.month}"  # noqa: E731
miles = lambda v: f"{round(abs(v), -2):,}".replace(",", ".")  # noqa: E731
metros = lambda v: f"{v:.2f}".replace(".", ",")  # noqa: E731
de5 = lambda cm: 5 * round(abs(cm) / 5)  # noqa: E731
lista = lambda x: x[0] if len(x) == 1 else ", ".join(x[:-1]) + (" e " if x[-1].startswith(("I", "i")) else " y ") + x[-1]  # noqa: E731


def por_dia(S, claves):
    """{día: valor} de una serie, o de varias sumadas en los días que tienen todas."""
    x = [{m.parse_t(t).astimezone(m.ART).date(): v for t, v in (S.get(k) or {}).get("points", []) if v is not None} for k in claves]
    return {d: sum(y[d] for y in x) for d in x[0] if all(d in y for y in x)}


def cambio(q, dias=7):
    """(primer día, último día) de la última semana medida, o None."""
    fin = max(q, default=None)
    return (fin - timedelta(days=dias), fin) if fin and fin - timedelta(days=dias) in q else None


def viajes(ciudad, niv):
    """{río: [desde, hasta] días hasta la ciudad}. Los que pasan por Itaipú suman los dos tramos. Todo medido (data/contraprueba.json y data/alto_parana.json)."""
    v = {k: cp.llegada(k, ciudad, niv) for k in ("itaipu", "iguazu")}
    c = json.loads(alto_parana.ARCHIVO.read_text("utf-8"))["travel"]["high" if cp.alto(niv, cp.configuracion()) == "high" else "low"]
    for k in A_ITAIPU if v["itaipu"] else ():
        a, b = alto_parana.dias_de_viaje(c[alto_parana.VIAJA[k]])
        v[k] = [a + v["itaipu"][0], b + v["itaipu"][1]]
    return v


def rios(ciudad, S, hoy, niv, base):
    v, out = viajes(ciudad, niv), []
    for i, nombre, lugar, claves, represa in RIOS:
        q = por_dia(S, claves)
        r = cambio(q)
        if not r or (hoy - r[1]).days > REGLAS["acuerdo"]["dato_maximo_dias"]:
            continue
        a, b = q[r[0]], q[r[1]]
        lim = (R["cambio_represa_pct"] if i == "itaipu" else R["cambio_pct"]) / 100
        nota = "Ya viene adentro del agua de Porto Primavera: no se suma aparte." if i == "paranaiba" else None
        if i == "iguazu":
            c = por_dia(S, ["q_af_iguazu"])
            f = max(c, default=None)
            if f and f >= r[1] and f - timedelta(days=1) in c and c[f] - c[f - timedelta(days=1)] >= max(500, .3 * c[f - timedelta(days=1)]):
                nota = f"Más arriba, en Salto Caxias, volvió a subir el {dm(f)}: de {miles(c[f - timedelta(days=1)])} a {miles(c[f])} m³/s."
            ayer = q.get(r[1] - timedelta(days=1))
            if b < a and ayer and b - ayer >= max(500, .3 * ayer):  # menos que hace una semana, pero el último día volvió a subir: se dice
                nota = f"Menos que hace 7 días, pero más que el día anterior: el {dm(r[1])} subió de {miles(round(ayer))} a {miles(round(b))} m³/s."
        out.append({"id": i, "name": nombre, "place": lugar, "trend": "igual" if abs(b - a) < lim * a else "más" if b > a else "menos", "from": {"date": r[0].isoformat(), "value": round(a)}, "to": {"date": r[1].isoformat(), "value": round(b)},
                    "unit": "m³/s", "arrives": [(r[1] + timedelta(days=k)).isoformat() for k in v[i]] if v.get(i) else None, "measured": True, "note": nota})
    if ciudad != "itati":  # el Paraguay desemboca más abajo de Itatí
        h = por_dia(S, ["h_clorinda"])
        r = cambio(h)
        if r and (hoy - r[1]).days <= REGLAS["acuerdo"]["dato_maximo_dias"]:
            d, arriba = h[r[1]] - h[r[0]], baja_de_arriba(S, hoy)
            out.append({"id": "paraguay", "name": "Paraguay", "place": "altura en Clorinda", "trend": "igual" if abs(d) < REGLAS["cambio_de_fase_m"] else "más" if d > 0 else "menos", "from": {"date": r[0].isoformat(), "value": h[r[0]]},
                        "to": {"date": r[1].isoformat(), "value": h[r[1]]}, "unit": "m", "arrives": [(r[1] + timedelta(days=k)).isoformat() for k in cp.configuracion()["travel"]["paraguay_days"]], "measured": True, "note": arriba and arriba["text"]})
        for t in base["tributaries"]:
            if t["id"] in ("bermejo", "pilcomayo"):
                p, d = t["next7"], deducido(S, hoy, t["id"])
                que = f"Trae cerca de {d['m3s']} m³/s (deducido de su altura en {d['place']}, no medido)." if d else "No encontramos su caudal publicado al día: no sabemos cuánta agua trae."
                out.append({"id": t["id"], "name": t["name"], "place": None, "trend": None, "from": None, "to": None, "unit": "m³/s", "arrives": None, "measured": False,
                            "deduced": d, "note": que + (f" En 7 días se esperan {p['mm']} mm; lo normal son {p['normal_mm']}." if p else "") + " La cuenta de la altura no mira este río."})
    return out


def deducido(S, hoy, rio):
    """El caudal de hoy del Bermejo o el Pilcomayo, sacado de su altura del día con lo medido en data/bermejo_pilcomayo.json: deducido, no medido.
    None si falta la altura, si es vieja o si se sale de lo medido. poca: menos que lo común en esta época."""
    h, c = por_dia(S, ["h_" + rio]), json.loads(DEDUCIDO.read_text("utf-8"))[rio]
    f, t = max(h, default=None), c["level_m_to_m3s"]
    if f is None or (hoy - f).days > REGLAS["acuerdo"]["dato_maximo_dias"] or not t[0][0] <= h[f] <= t[-1][0]:
        return None
    a, b = max(x for x in t if x[0] <= h[f]), min(x for x in t if x[0] >= h[f])
    q = a[2] + (b[2] - a[2]) * ((h[f] - a[0]) / (b[0] - a[0]) if b[0] > a[0] else 0)
    return {"m3s": 5 * round(q / 5), "level_m": h[f], "date": f.isoformat(), "error_m3s": c["error_m3s"], "poca": q < (c["dec_jan_m3s"][0] if f.month in (12, 1) else c["typical_m3s"]), "place": c["place"]}


def baja_de_arriba(S, hoy):
    """¿El Paraguay ya baja en Concepción? {'cm', 'since', 'text'} o None. Los mismos cortes que el aviso de más (cuenca.baja_de_verdad)."""
    h = por_dia(S, ["h_concepcion"])
    f = max(h, default=None)
    if not f or (hoy - f).days > 2 or f - timedelta(days=1) not in h:
        return None
    v = {d: x for d, x in h.items() if (f - d).days <= 14}
    alto = max(d for d in v if v[d] == max(v.values()))
    cm = round((v[alto] - v[f]) * 100)
    if cm < REGLAS["aviso_de_mas"]["baja_arriba_cm"] or v[f] >= v[f - timedelta(days=1)]:
        return None
    return {"cm": cm, "since": alto.isoformat(), "text": f"Más arriba, en Concepción, ya baja: {cm} cm desde el {dm(alto)}."}


def medido(rr, S, hoy, alto_p, niv, ciudad):
    """Hasta qué día el agua que llega ya salió de Itaipú, y qué dicen después los ríos de Brasil."""
    it = next((r for r in rr if r["id"] == "itaipu"), None)
    if not it:
        return None, None
    ult, (a, b) = date.fromisoformat(it["to"]["date"]), cp.llegada("itaipu", ciudad, niv)
    todo, algo = ult + timedelta(days=a), ult + timedelta(days=b)
    t = f"Toda el agua de Itaipú que llega hasta el {dm(todo)} ya salió de la represa y está medida. La última ya medida termina de pasar el {dm(algo)}."
    v, prox = (alto_p or {}).get("coming"), None
    k = json.loads(ARCHIVO.read_text("utf-8"))["itaipu"]
    if v and v["change_m3s"] < 0 and it["to"]["value"] > R["itaipu_desde_m3s"] and -v["change_m3s"] >= max(v["margin_m3s"], R["itaipu_baja_pct"] / 100 * it["to"]["value"]) and k["of_10"] >= REGLAS["frase"]["segura_desde"]:
        prox = {"date": (ult + timedelta(days=v["days"])).isoformat(), "change_m3s": v["change_m3s"], "margin_m3s": v["margin_m3s"], "of_10": min(9, k["of_10"])}
        t += (f" Después manda lo que todavía viene por los ríos de Brasil: por lo que ya se midió ahí, el {dm(ult + timedelta(days=v['days']))} Itaipú soltaría unos {miles(v['change_m3s'])} m³/s menos ({miles(v['margin_m3s'])} más o menos). "
              f"Cuando esos ríos bajaban así, Itaipú soltó menos {prox['of_10']} de cada 10 veces.")
    else:
        t += " Después depende de lo que traigan los ríos de Brasil y de la lluvia."
    # la frase corta: la misma comparación que la tabla (hace 7 días). Cuándo llega, desde el día en que más soltó
    q, partes = por_dia(S, ["q_itaipu_out"]), []
    q = {d: x for d, x in q.items() if (ult - d).days <= 10 and d <= ult}
    pico = max(d for d in q if q[d] == max(q.values()))
    llega = ""
    if it["trend"] == "menos":
        partes.append(f"Itaipú suelta {miles(it['from']['value'] - it['to']['value'])} m³/s menos que el {dm(date.fromisoformat(it['from']['date']))}")
        desde = pico + timedelta(days=1 + a)
        llega = " Lo de Itaipú, ya medido, " + (f"está llegando y sigue hasta el {dm(algo)}." if desde <= hoy else f"llega entre el {dm(desde)} y el {dm(algo)}.")
    ig = next((r for r in rr if r["id"] == "iguazu" and r["trend"] == "menos"), None)
    if ig:
        partes.append(f"el Iguazú trae {miles(ig['from']['value'] - ig['to']['value'])} menos que el {dm(date.fromisoformat(ig['from']['date']))}" if partes else
                      f"El Iguazú trae {miles(ig['from']['value'] - ig['to']['value'])} m³/s menos que el {dm(date.fromisoformat(ig['from']['date']))}")
        if (ig["note"] or "").startswith("Menos que"):
            partes[-1] += f", aunque el {dm(date.fromisoformat(ig['to']['date']))} volvió a subir"
    linea = " y ".join(partes) + "." + llega if partes else None
    return {"last": ult.isoformat(), "all_until": todo.isoformat(), "some_until": algo.isoformat(), "itaipu_next": prox, "text": t}, linea


def si_llueve(cuenca, ciudad, k, fecha, margen):
    """El mismo día, sin una gota más, con la lluvia prevista y con el doble en todos los días hasta ahí.
    margen: cuántos cm más alto que lo calculado puede estar ese día (el borde de la zona gris). double_sure: con el doble bajaría aun con ese margen."""
    x = {}
    for n, f in (("none", 0), ("forecast", 1), ("double", 2)):
        s = cuenca.sendas(ciudad, lluvia_x=f)
        if not s or len(s["paths"]["normal"]) <= k:
            return None
        x[n + "_cm"] = round((s["paths"]["normal"][k] - s["paths"]["normal"][0]) * 100)
    x["double_sure"] = margen is not None and x["double_cm"] + margen < 0
    dice = lambda cm: "casi igual que hoy" if de5(cm) == 0 else f"unos {de5(cm)} cm {'más bajo' if cm < 0 else 'más alto'} que hoy"  # noqa: E731
    x["text"] = f"Cálculo nuestro para el {dm(fecha)}: sin una gota más, el río estaría {dice(x['none_cm'])}. Con la lluvia prevista, {dice(x['forecast_cm'])}. Si llueve el doble, {dice(x['double_cm'])}." + (f" Ese día puede estar hasta {de5(margen)} cm más alto que lo calculado." if margen else "")
    if x["none_cm"] < x["forecast_cm"] < 0:
        x["text"] += " La baja sale del agua y la lluvia que ya se midieron; la lluvia que falta caer la achica."
    return x


def si_doble(si):
    """Se afirma que igual baja solo si el margen no llega a cero."""
    return " Si llueve el doble, igual bajaría, pero menos." if si["double_sure"] else " Si llueve el doble, no sabemos si bajaría."


def lluvia(base, cuenca, si):
    """Lluvia prevista en el Alto Paraná a 7 días y cuánto se cumplió una previsión así."""
    tri, ctl = {t["id"]: t for t in base["tributaries"]}, (base.get("rain_check") or {}).get("zones", {})

    def suma(ids):
        x = [(tri[i]["area_km2"], (ctl.get("iguazu_afluente" if i == "iguazu" else i) or {}).get("7"), tri[i]["next7"]) for i in ids]
        if any(not z or z["best_mm"] is None or set(z["best_by"]) == {"open_meteo"} or not n for _, z, n in x):  # el acierto se midió con la NOAA y el europeo
            return None
        tot = sum(a for a, _, _ in x)
        return sum(a * z["best_mm"] for a, z, _ in x) / tot, sum(a * n["normal_mm"] for a, _, n in x) / tot
    r = suma(ALTO_PARANA)
    if not r:
        return None, None
    mm, normal = r
    med, c, seg = json.loads(ARCHIVO.read_text("utf-8"))["rain"], REGLAS["lluvia_comparada"], REGLAS["frase"]["segura_desde"]
    n, dob = min(9, med["little"]["of_10"]), min(9, med["double"]["of_10"])
    poca = mm <= c["poca"] * normal
    dice = "poca lluvia" if poca else "más lluvia que lo normal" if mm >= c["mucha"] * normal else "una lluvia parecida a lo normal"
    t = f"En el Alto Paraná se espera {dice}: {round(mm)} mm en 7 días (normal, {round(normal)})."
    dt = f"En el Alto Paraná no llovió más del doble de lo previsto {dob} de cada 10 veces." if mm >= R["lluvia_minima_mm"] and dob >= seg else None
    of = n if poca and n >= seg else None
    linea = t + (f" Una previsión así se cumplió {of} de cada 10 veces." if of else "")
    t += f" Cuando se previó así de poca, llovió menos que lo normal {of} de cada 10 veces." if of else ""
    ce, cerca = suma(CERCA), None
    if ce:
        k = ce[0] / ce[1] if ce[1] else 1
        cerca = f"Más cerca, en el Iguazú y Misiones, se esperan {round(ce[0])} mm (normal, {round(ce[1])}): " + ("menos que lo normal." if k <= c["poca"] else "más que lo normal, y esa lluvia llega antes." if k >= c["mucha"] else "parecido a lo normal.")
        if k >= c["mucha"]:  # va en contra: tiene que verse
            linea += f" Más cerca, en el Iguazú y Misiones, más que lo normal: {round(ce[0])} mm (normal, {round(ce[1])})."
    if si:
        linea += si_doble(si)
    f = [cuenca.futuro[i] for i in ALTO_PARANA]
    tarde = None
    n = min(len(x) for x in f)
    if n >= 12:
        tot = sum(tri[i]["area_km2"] for i in ALTO_PARANA)
        tarde = f"Del {dm(cuenca.hoy + timedelta(days=8))} al {dm(cuenca.hoy + timedelta(days=n))} se anuncian {round(sum(tri[i]['area_km2'] * sum(x[7:n]) for i, x in zip(ALTO_PARANA, f)) / tot)} mm más (normal, unos {round(sum(tri[i]['area_km2'] * sum(cuenca.tipica(i, cuenca.hoy + timedelta(days=k)) for k in range(8, n + 1)) for i in ALTO_PARANA) / tot)}), pero tan lejos la previsión casi no acierta: por eso decimos si bajaría y no cuánto."
    return {"mm": round(mm), "normal_mm": round(normal), "days": 7, "of_10": of, "seasons": med["little"]["seasons"], "text": t, "double_of_10": dob if dt else None, "double_text": dt, "nearby": {"mm": round(ce[0]), "normal_mm": round(ce[1])} if ce else None, "nearby_text": cerca, "later_text": tarde}, linea


def del_ina(ina, ciudad, hoy, h_hoy, propios):
    """Lo que el INA calcula para Corrientes en los mismos días. En las otras dos se dice que es de Corrientes."""
    if not ina or (hoy - m.parse_t(ina["issued_at"]).astimezone(m.ART).date()).days > 7:
        return None, None
    pts = [p for p in ina["points"] if p["date"] > hoy.isoformat()]
    if not pts or h_hoy is None:
        return None, None
    ig = ciudad == "corrientes"
    out = [{"date": p["date"], "ina_m": p["level_m"], "low_m": p["low_m"], "high_m": p["high_m"], "own_m": (o := propios.get(p["date"]) if ig else None), "diff_cm": None if o is None else round((o - p["level_m"]) * 100)} for p in pts]
    baja = pts[-1]["level_m"] <= h_hoy - REGLAS["acuerdo"]["baja_cm"] / 100
    f = lambda k: lista([f"{metros(p[k])} m el {dm(date.fromisoformat(p['date']))}" for p in out])  # noqa: E731
    if ig:
        linea = f"El INA {'también calcula que baja' if baja else 'no calcula una baja'}: {f('ina_m')}." + (f" Nosotros: {f('own_m')}." if all(p["own_m"] is not None for p in out) else "")
    else:
        linea = f"El INA no da alturas para {CIUDADES[ciudad]}. Para Corrientes {'también calcula una baja' if baja else 'no calcula una baja'}: {f('ina_m')}."
    e = m.parse_t(ina["issued_at"]).astimezone(m.ART)
    return {"issued_at": ina["issued_at"], "city": "corrientes", "agrees": baja, "points": out, "text": linea + f" Es su cálculo del {dm(e)}."}, linea


def corto(filas):
    """Los renglones que van pegados a la curva. El que no entra en 'renglon_letras' no se corta: no va, y queda en las pruebas."""
    return [{"id": i, "dir": d, "head": h, "text": t} for i, d, h, t in filas if t and len(f"{h}: {t}") <= R["renglon_letras"]]


def cortos(ciudad, S, hoy, rr, med, si, llu, di, contra_corta):
    f, it = [], next((r for r in rr if r["id"] == "itaipu"), None)
    if it and med:
        a, b = it["from"]["value"], it["to"]["value"]
        if it["trend"] == "menos":
            f.append(("medido", "baja", "Ya medido", f"Itaipú suelta {round(100 * (a - b) / a)} % menos que el {dm(date.fromisoformat(it['from']['date']))}. Llega acá entre el {dm(date.fromisoformat(med['all_until']))} y el {dm(date.fromisoformat(med['some_until']))}."))
        else:
            ig = next((r for r in rr if r["id"] == "iguazu" and r["trend"] == "menos"), None)
            if ig:
                f.append(("medido", "baja", "Ya medido", f"el Iguazú trae {round(100 * (1 - ig['to']['value'] / ig['from']['value']))} % menos que el {dm(date.fromisoformat(ig['from']['date']))}, en Andresito."))
    if contra_corta:
        f.append(("en_contra", "sube", "En contra", contra_corta))
    doble = si_doble(si).strip().replace(", pero menos", "").replace(" en esos días", "") if si else ""
    if llu:
        f.append(("lluvia", "lluvia", "Lluvia en el Alto Paraná", f"{llu['mm']} mm en 7 días (normal, {llu['normal_mm']}). {doble}".strip()))
    if di:
        pts = " y ".join(f"{metros(p['ina_m'])} m el {dm(date.fromisoformat(p['date']))}" for p in di["points"][:2])
        cerca = all(p["diff_cm"] is not None and abs(p["diff_cm"]) <= R["ina_parecido_cm"] for p in di["points"])
        if ciudad == "corrientes":
            f.append(("ina", "ina", "El INA calcula parecido" if di["agrees"] and cerca else "El INA también calcula que baja, pero otra altura" if di["agrees"] else "El INA calcula otra cosa", pts + "."))
        else:
            f.append(("ina", "ina", "El INA, para Corrientes", ("también calcula una baja, " if di["agrees"] else "no calcula una baja, ") + pts + "."))
    return corto(f)


def bloque(ciudad, S, cuenca, base, alto_p, acuerdo, camino, ina, niv, altos):
    """camino: {fecha: altura} de la curva que se dibuja en esta ciudad. altos: {fecha: borde de arriba de la zona gris}."""
    u = m.ultimo(S.get("h_" + ciudad))
    if not acuerdo or not u:
        return None
    hoy, fecha = u[0].astimezone(m.ART).date(), date.fromisoformat(acuerdo["date"])
    k = (fecha - hoy).days
    rr = rios(ciudad, S, hoy, niv, base)
    med, l_med = medido(rr, S, hoy, alto_p, niv, ciudad)
    si = si_llueve(cuenca, ciudad, k, fecha, round((altos[acuerdo["date"]] - camino[acuerdo["date"]]) * 100) if altos.get(acuerdo["date"]) else None)
    llu, l_llu = lluvia(base, cuenca, si)
    di, l_ina = del_ina(ina, ciudad, hoy, niv, camino)
    py, suben = next((r for r in rr if r["id"] == "paraguay"), None), [r["name"][0].lower() + r["name"][1:] if r["id"] == "sur" else "el " + r["name"] for r in rr if r["id"] in A_ITAIPU + ("iguazu",) and r["trend"] == "más"]
    contra, contra_corta = [], None
    if py and py["trend"] == "más":
        contra_corta = f"el Paraguay subió {round((py['to']['value'] - py['from']['value']) * 100)} cm en 7 días en Clorinda y frena la bajada."
        contra.append(f"El Paraguay todavía sube ({round((py['to']['value'] - py['from']['value']) * 100)} cm en 7 días en Clorinda) y frena la bajada." + (" " + py["note"] if py["note"] else ""))
    elif suben:
        contra_corta = f"{'trae' if len(suben) == 1 and not suben[0].startswith('ríos') else 'traen'} más agua que hace 7 días {lista(suben)}."
        contra.append(f"Traen más agua que hace una semana: {lista(suben)}." if len(suben) > 1 or suben[0].startswith("ríos") else f"Trae más agua que hace una semana: {suben[0]}.")
    if not contra and llu and (z := llu["nearby"]) and z["mm"] >= REGLAS["lluvia_comparada"]["mucha"] * z["normal_mm"]:
        contra_corta = f"en el Iguazú y Misiones se espera más lluvia que lo normal: {z['mm']} mm en 7 días."
    lineas = [("medido", "baja", l_med), ("en_contra", "sube", contra[0] if contra else None), ("lluvia", "neutro", l_llu), ("ina", "baja" if di and di["agrees"] else "sube", l_ina)]
    sin = [r["name"] for r in rr if not r["measured"] and not r["deduced"]]
    return {"kind": "baja", "title": "¿Por qué bajaría?", "short": cortos(ciudad, S, hoy, rr, med, si, llu, di, contra_corta), "date": fecha.isoformat(), "days": k, "lines": [{"id": i, "tone": t, "text": x} for i, t, x in lineas if x], "rivers": rr, "measured": med, "if_rain": si, "rain": llu, "ina": di,
            "unknown": f"No sabemos cuánta agua traen hoy {lista(['el ' + n.split(' (')[0] for n in sin])}: no encontramos quién publique su caudal al día." if sin else None}


def paraguay(ciudad, S, base, over, cert, outlook):
    """Asunción, Clorinda y Formosa: lo medido río arriba, la lluvia que se espera y si la altura de la curva es confiable."""
    h = por_dia(S, ["h_" + ciudad])
    hoy = max(h, default=None)
    if not hoy:
        return None
    li, arriba, n = [], baja_de_arriba(S, hoy), REGLAS["vista"]["dias_promedio"]
    c, v = [], None
    if arriba:
        li.append(("medido", "baja", f"En Concepción, río arriba, el Paraguay ya baja: {arriba['cm']} cm desde el {dm(date.fromisoformat(arriba['since']))}."))
    if hoy - timedelta(days=n) in h:
        v = round((h[hoy] - h[hoy - timedelta(days=n)]) * 100 / n)
        s7 = round((h[hoy] - h[hoy - timedelta(days=7)]) * 100) if hoy - timedelta(days=7) in h else None
        if v > 0 and s7 and s7 > 0:
            c.append(("medido", "sube", "Ya medido", f"en {CIUDADES[ciudad]} subió {s7} cm en 7 días. Ahora sube unos {v} cm por día."))
        elif v:
            c.append(("medido", "sube" if v > 0 else "baja", "Ya medido", f"en {CIUDADES[ciudad]} {'sube' if v > 0 else 'ya baja'} unos {abs(v)} cm por día."))
        if v > 0 and arriba and (hoy - date.fromisoformat(arriba["since"])).days <= R["agua_en_camino_dias"]:
            c.append(("en_camino", "sube", "Deducido, no medido", f"falta llegar agua que pasó por Concepción antes del {dm(date.fromisoformat(arriba['since']))}."))
        li.append(("aca", "sube" if v > 0 else "baja" if v < 0 else "neutro", f"En {CIUDADES[ciudad]} " + (f"todavía {'sube' if v > 0 else 'baja'} unos {abs(v)} cm por día." if v > 0 else f"ya baja unos {abs(v)} cm por día." if v < 0 else "está casi quieto.") + (" No sabemos qué día empezaría a bajar acá." if arriba and v > 0 else "")))
    g = base["groups"]["paraguay_arriba"]["next"]
    if g and g["ratio"] and g["ratio"] >= REGLAS["lluvia_comparada"]["mucha"]:
        li.append(("lluvia", "sube", f"En el Chaco y el centro y norte de Paraguay se esperan {g['mm']} mm en {g['days']} días (normal, {g['normal_mm']}): puede demorar la bajada."))
    if arriba:
        c.append(("a_favor", "baja", "A favor", f"en Concepción, río arriba, ya bajó {arriba['cm']} cm desde el {dm(date.fromisoformat(arriba['since']))}."))
    if g and g["ratio"]:
        z = REGLAS["lluvia_comparada"]
        c.append(("lluvia", "lluvia", "Lluvia río arriba", f"{g['mm']} mm en {g['days']} días (normal, {g['normal_mm']})." + (" Puede demorar la bajada." if g["ratio"] >= z["mucha"] else "")))
    if outlook:
        li.append(("ina", "neutro", outlook))
    siete = ((cert or {}).get("levels") or {}).get("7")
    mal = "nuestra cuenta se viene pasando" if over else "nuestra cuenta acertó menos de la mitad de las veces a 7 días" if siete is not None and siete < 50 else None
    return {"kind": "paraguay", "title": "¿Por qué sigue subiendo?" if v and v > 0 else "¿Qué pasa con el río?", "short": corto(c), "lines": [{"id": i, "tone": t, "text": x} for i, t, x in li], "number_ok": not mal,
            "number_text": mal and f"La altura exacta de la curva no es confiable después del tercer día: en esta crecida {mal}."} if li else None


def seguro(ciudad, S, cuenca, base, alto_p, baja, puntos, ina, niv, outlook):
    """Para estado.py: un error de este bloque nunca frena la página."""
    try:
        if ciudad in ("asuncion", "clorinda", "formosa"):
            return paraguay(ciudad, S, base, baja["over"], baja["certainty"], outlook)
        return bloque(ciudad, S, cuenca, base, alto_p, baja["agree"], {p["date"]: p["level_m"] for p in puntos}, ina, niv, {p["date"]: p.get("high_m") for p in puntos})
    except Exception as e:
        print(f"Pruebas de por qué baja, {ciudad}: no se pudo calcular ({type(e).__name__}: {e})")
        return None
