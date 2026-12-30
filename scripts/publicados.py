"""Lo que dijimos y lo que pasó.

Guarda, una vez por día, el pronóstico que se publicó (data/pronosticos_publicados.json) y lo compara con lo que después se midió.
Nunca se mezcla con lo "rehecho después": eso es la cuenta de hoy puesta en un día pasado, con la lluvia que de verdad cayó, y además ya aprendió de esta crecida. No prueba cuánto habríamos acertado ese día.

data/pronosticos_publicados.json:
{"note", "days": {"2026-12-29": {"at": "2026-12-29T23:11-03:00", "cities": {"corrientes": {"from": "2026-12-29", "level": 8.31, "first": "2026-12-30", "cm": [835, …16], "low": […], "high": […], "lower": "2027-01-08" o null}}}},
 "ina": {"2026-12-29": [["2027-01-05", 7.85, 8.22, 8.65], …]}}      lo que calculó el INA para Corrientes en cada emisión
Un renglón por día y no más de REGLAS "publicado.guardar_dias". Del mismo día queda lo último que se publicó. lower: el día en que dijimos "más bajo que hoy".

Lo que devuelve bloque(), y queda en ciudad["track"]:
{
  "since": "2026-12-29" o null,                                         primer día guardado
  "published": [{"said": "2026-12-29", "for": "2027-01-01", "days": 3, "said_m", "low_m", "high_m", "measured_m", "error_cm": 4, "inside": true}],   publicado de verdad. error_cm: + dijo de más, - dijo de menos
  "claims":    [{"said", "for", "than_m": 8.31, "measured_m", "ok": true}],                 cada "más bajo que hoy" que publicamos, ya vencido
  "redone":    [{"said", "for", "days": 7, "said_m", "measured_m", "error_cm"}] ,           REHECHO DESPUÉS. Se muestra siempre con esas palabras
  "ina":       [{"said", "for", "days", "said_m", "low_m", "high_m", "measured_m", "error_cm", "inside"}],   lo que había calculado el INA (solo Corrientes)
  "text": "…", "redone_text": "…" o null, "ina_text": "…" o null
}
"""
from __future__ import annotations

from datetime import date, timedelta

import motor as m
from reglas import REGLAS

R = REGLAS["publicado"]
NOTA = "Generado por scripts/publicados.py. Lo que la página publicó cada día, en cm. No se corrige después."
dm = lambda s: f"{int(s[8:10])}/{int(s[5:7])}"  # noqa: E731
metros = lambda v: f"{v:.2f}".replace(".", ",")  # noqa: E731


# ---------------------------------------------------------------- guardar
def resumir(estado):
    """El pronóstico de los días 1 a 16 de cada ciudad, chico."""
    out = {}
    for c in estado["cities"]:
        p = [x for x in c["own"]["points"] if x["forecast"]]
        if p and c["observed"]:
            u, cm = c["observed"][-1], lambda k: [round(x[k] * 100) for x in p]  # noqa: B023
            out[c["id"]] = {"from": u["date"], "level": u["level_m"], "first": p[0]["date"], "cm": cm("level_m"), "low": cm("low_m"), "high": cm("high_m"), "lower": ((c["fall"] or {}).get("agree") or {}).get("date")}
    return out


def agregar(todo, estado):
    """Suma lo que se publica ahora. Devuelve otro objeto: el de antes no se toca."""
    todo = {"note": NOTA, "days": dict((todo or {}).get("days", {})), "ina": dict((todo or {}).get("ina", {}))}
    c = resumir(estado)
    if c:
        todo["days"][estado["generated_at"][:10]] = {"at": estado["generated_at"], "cities": c}
    ina = next((c["ina"] for c in estado["cities"] if c["ina"]), None)
    if ina:
        dia = ina["issued_at"][:10]
        todo["ina"][dia] = [[p["date"], p["low_m"], p["level_m"], p["high_m"]] for p in ina["points"] if p["date"] > dia]
    for k in ("days", "ina"):
        x = todo[k]
        corte = (date.fromisoformat(max(x)) - timedelta(days=R["guardar_dias"] - 1)).isoformat() if x else ""
        todo[k] = {d: x[d] for d in sorted(x) if d >= corte}
    return todo


def escribir(ruta, todo):
    """Un renglón por día: cada actualización cambia uno solo."""
    import json
    f = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    g = lambda x: "{\n" + ",\n".join(f'"{d}":{f(v)}' for d, v in x.items()) + "\n}"  # noqa: E731
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(f'{{"note":{f(todo["note"])},\n"days":{g(todo["days"])},\n"ina":{g(todo["ina"])}}}\n', "utf-8")
    tmp.replace(ruta)


# ---------------------------------------------------------------- comparar
def medidas(S, ciudad):
    return {m.parse_t(t).astimezone(m.ART).date().isoformat(): v for t, v in (S.get("h_" + ciudad) or {}).get("points", []) if v is not None}


def mas(d, k):
    return (date.fromisoformat(d) + timedelta(days=k)).isoformat()


def fila(dicho, para, dijo, midio, lo=None, hi=None):
    x = {"said": dicho, "for": para, "days": (date.fromisoformat(para) - date.fromisoformat(dicho)).days, "said_m": round(dijo, 2), "measured_m": midio, "error_cm": round((dijo - midio) * 100)}
    return x if lo is None else {**x, "low_m": lo, "high_m": hi, "inside": lo <= midio <= hi}


def contar(filas):
    """'3 veces dijo de más y 2 de menos; la peor, 27 cm de más'"""
    p, n = sum(f["error_cm"] > 0 for f in filas), sum(f["error_cm"] < 0 for f in filas)
    w = max(filas, key=lambda f: abs(f["error_cm"]))
    v = lambda k: "1 vez" if k == 1 else f"{k} veces"  # noqa: E731
    t = " y ".join(x for x in (f"{v(p)} dijo de más" if p else "", f"{v(n)} dijo de menos" if n else "") if x) or "dio justo"
    return t + (f". La peor: {abs(w['error_cm'])} cm de {'más' if w['error_cm'] > 0 else 'menos'}, para el {dm(w['for'])}" if w["error_cm"] else "")


def rehecho(cuenca, ciudad, h):
    """La cuenta de hoy puesta en los días pasados. Nunca es lo que se publicó."""
    out = []
    for k in range(7, 7 + R["rehechos"]):
        s = cuenca.sendas(ciudad, k)
        para = s and (s["from"] + timedelta(days=7)).isoformat()
        if s and para in h and len(s["paths"]["normal"]) > 7:
            out.append(fila(s["from"].isoformat(), para, s["paths"]["normal"][7], h[para]))
    return out


def bloque(ciudad, S, todo, cuenca):
    todo, h = todo or {}, medidas(S, ciudad)
    por, pub, dichos = {}, [], []
    for dia, x in sorted(todo.get("days", {}).items()):
        if ciudad in x["cities"]:
            por[x["cities"][ciudad]["from"]] = x["cities"][ciudad]  # dos publicaciones con la misma lectura son una sola: vale la última
    for desde, x in por.items():
        for k in R["a_dias"]:
            para = mas(desde, k)
            j = (date.fromisoformat(para) - date.fromisoformat(x["first"])).days
            if para in h and 0 <= j < len(x["cm"]):
                pub.append(fila(desde, para, x["cm"][j] / 100, h[para], x["low"][j] / 100, x["high"][j] / 100))
        if x.get("lower") in h:
            dichos.append({"said": desde, "for": x["lower"], "than_m": x["level"], "measured_m": h[x["lower"]], "ok": h[x["lower"]] < x["level"]})
    pub = sorted(pub, key=lambda f: (f["for"], -f["days"]), reverse=True)[:R["filas"]]
    since = min(todo.get("days", {}), default=None)
    if pub:
        n = sum(f["inside"] for f in pub)
        t = f"De {len(pub)} alturas que publicamos y ya se midieron, {n} {'quedó' if n == 1 else 'quedaron'} dentro del margen. {contar(pub)[0].upper()}{contar(pub)[1:]}." if len(pub) > 1 else \
            f"La primera que ya se midió: para el {dm(pub[0]['for'])} dijimos {metros(pub[0]['said_m'])} m y midió {metros(pub[0]['measured_m'])}."
    else:
        t = f"Guardamos cada pronóstico desde el {dm(since)}. Todavía no hay ninguno para comparar." if since else "Todavía no guardamos ningún pronóstico."
    if dichos:
        b = sum(x["ok"] for x in dichos)
        t += f" Dijimos «más bajo que hoy» {len(dichos)} {'vez' if len(dichos) == 1 else 'veces'}: se cumplió {b}."
    red = rehecho(cuenca, ciudad, h) if ciudad in REGLAS["modelo"] else []
    ina = [fila(d, p[0], p[2], h[p[0]], p[1], p[3]) for d, pp in sorted(todo.get("ina", {}).items(), reverse=True) for p in pp if p[0] in h and None not in p] if ciudad == "corrientes" else []
    return {"since": since, "published": pub, "claims": dichos, "redone": red, "ina": ina, "text": t,
            "redone_text": f"Rehecho después: es la cuenta de hoy puesta en los días pasados, con la lluvia que de verdad cayó. Esos días no la sabíamos, y la cuenta ya aprendió de parte de esta crecida: no prueba cuánto habríamos acertado. A 7 días, {contar(red)}." if red else None,
            "ina_text": "El INA: " + "; ".join(f"el {dm(f['said'])} calculó {metros(f['said_m'])} m para el {dm(f['for'])} y midió {metros(f['measured_m'])}" for f in ina[:3]) + "." if ina else None}
