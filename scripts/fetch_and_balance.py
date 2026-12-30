#!/usr/bin/env python3
"""Baja las fuentes, calcula y escribe data/estado_parana.json.

  python scripts/fetch_and_balance.py            con red
  python scripts/fetch_and_balance.py --offline  recalcula con los últimos insumos guardados

Si una fuente falla se usa su último dato válido, con su fecha original y el error anotado.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import fuentes as fu  # noqa: E402
import publicados  # noqa: E402
import servicios_lluvia  # noqa: E402
from estado import construir  # noqa: E402
from motor import ART, ultimo, vencido  # noqa: E402
from reglas import REGLAS  # noqa: E402
from textos import CIUDADES  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
DATA = RAIZ / "data"
PUBLICADO = DATA / "pronosticos_publicados.json"  # lo que se publicó cada día, para comparar después
# Se muestran, pero no entran en ninguna cuenta: si fallan, se dice solo en Fuentes (REGLAS.md, sección 3)
# La NOAA y MET Noruega entran solo si Open-Meteo lleva más de un día sin responder (servicios_lluvia.para_la_cuenta)
NO_ENTRAN = ("Noticias", "INA pronóstico", "INA reporte", "Lluvia NOAA", "Lluvia MET Noruega", "Lluvia SMN", "INA h_bermejo", "INA h_pilcomayo")
NOMBRES = {"q_yacyreta_out": "lo que sale de Yacyretá", "q_yacyreta_in": "lo que entra a Yacyretá", "q_andresito": "caudal del Iguazú",
           "q_clorinda": "caudal del Paraguay", "q_af_pantanal": "caudal del Paraguay en Porto Murtinho (Brasil)", "h_iguazu": "altura de Puerto Iguazú", "h_itaibate": "altura de Itá Ibaté", "h_bermejo": "altura del Bermejo en El Colorado", "h_pilcomayo": "altura del Pilcomayo en Misión La Paz",
           "h_concepcion": "altura de Concepción (Paraguay)", "h_rosario": "altura de Rosario (Paraguay)", **{"h_" + k: "altura de " + v for k, v in CIUDADES.items()}}


def leer(p, defecto=None):
    return json.loads(p.read_text("utf-8")) if p.exists() else defecto


def guardar(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", "utf-8")
    tmp.replace(p)  # nunca queda un archivo a medio escribir


def unir(vieja, nueva):
    """Suma puntos nuevos a los guardados y conserva los últimos 60."""
    def clave(t):  # la lectura de las 00:00 se guarda como fecha sola, así no se duplica
        return t[:10] if t[10:16] == "T00:00" else t

    pts = {clave(t): v for t, v in (vieja or {}).get("points", [])}
    pts.update({clave(t): v for t, v in nueva["points"]})
    return {**nueva, "points": [list(x) for x in sorted(pts.items())][-60:]}


def comparar(a, b, unidad):
    """Diferencia media entre dos fuentes del mismo dato, en los días que publicaron las dos: % en caudales, metros en alturas."""
    x, y = ({t[:10]: v for t, v in s["points"]} for s in (a, b))
    d = [abs(x[t] - y[t]) / (abs(x[t]) or 1) * 100 if unidad == "m3/s" else abs(x[t] - y[t]) for t in x.keys() & y.keys()]
    return {"days": len(d), "diff": round(sum(d) / len(d), 1 if unidad == "m3/s" else 2) if d else None, "unit": "%" if unidad == "m3/s" else "m"}


def elegir(ins, k, ahora):
    """Dos fuentes del mismo dato: manda la de siempre. La otra entra solo si la de siempre está vieja, la otra trae algo más nuevo y las dos venían coincidiendo."""
    c, r, s = REGLAS["respaldo"], ins["respaldos"][k], ins["series"].get(k)
    if s and s["source"] != r["source"]:
        r["compare"] = comparar(s, r, r["unit"])
    x = r.get("compare") or {"days": 0, "diff": None, "unit": "%"}
    coincide = x["days"] >= c["dias_minimos"] and x["diff"] <= c["diferencia_pct" if x["unit"] == "%" else "diferencia_m"]
    us, ur = ultimo(s), ultimo(r)
    if coincide and ur and (not us or s["source"] == r["source"] or vencido(us[0], ahora, REGLAS["dato_viejo_horas"]) and ur[0] > us[0]):
        ins["series"][k] = {x: r[x] for x in ("unit", "source", "url", "points", "captured_at")}
    return {**x, "used": (ins["series"].get(k) or {}).get("source")}


def actualizar(ins, cal, ahora):
    """Intenta cada fuente por separado. Devuelve el registro de lo que anduvo y lo que no."""
    reg, sello = [], ahora.isoformat(timespec="minutes")

    def ult(*claves):  # fecha del último dato guardado de esas series
        return min((ultimo(ins["series"][k])[0].astimezone(ART).date().isoformat() for k in claves if ultimo(ins["series"].get(k))), default=None)

    def intentar(nombre, fn, ok, claves, org, que, ultima):
        info = {"org": org, "what": que, "used": nombre not in NO_ENTRAN and not nombre.startswith("Respaldo")}
        try:
            ok(fn())
            reg.append({"name": nombre, "ok": True, "error": None, **info, "last": ultima()})
        except Exception as e:
            for k in claves:
                if k in ins["series"]:
                    ins["series"][k]["error"] = f"Último dato válido; falló la fuente: {str(e)[:160]}"
            reg.append({"name": nombre, "ok": False, "error": str(e)[:200], **info, "last": ultima()})

    def serie(k):
        def f(r):
            r = {x: r[x] for x in ("unit", "source", "url", "points")}
            # Una serie nueva de otra fuente no se mezcla con la vieja
            v = ins["series"].get(k)
            ins["series"][k] = {**unir(v if v and v["source"] == r["source"] else None, r), "captured_at": sello}
        return f

    for k in fu.INA_ESTACIONES:
        def ok(r, k=k):
            serie(k)(r)
            if "alert_m" in r:  # la media diaria, que es el respaldo, no las trae: quedan las últimas
                ins["meta"][k[2:]] = {x: r[x] for x in ("alert_m", "evac_m", "datum_masl")}
        intentar(f"INA {k}", lambda k=k: fu.ina_altura(k), ok, [k], "INA", NOMBRES[k], lambda k=k: ult(k))
    for k in [k for k in fu.INA_DIARIAS if k not in fu.INA_ESTACIONES]:
        intentar(f"INA {k}", lambda k=k: fu.ina_diaria(k), serie(k), [k], "INA", NOMBRES[k], lambda k=k: ult(k))
    for p, (_, nombre, *_) in fu.DMH_PUERTOS.items():
        intentar(f"DMH {nombre}", lambda p=p: fu.dmh(p), serie("h_" + p), ["h_" + p], "DMH", NOMBRES["h_" + p], lambda p=p: ult("h_" + p))
    intentar("ONS Itaipú", fu.ons_itaipu, lambda r: [serie(k)(v) for k, v in r.items()], ["q_itaipu_out", "q_itaipu_spill"], "ONS", "caudal de Itaipú", lambda: ult("q_itaipu_out"))
    intentar("ONS afluentes", fu.ons_afluentes, lambda r: [serie(k)(v) for k, v in r.items()], [], "ONS", "caudal de los afluentes de Brasil",
             lambda: ult(*("q_af_" + k for k in fu.ONS_AFLUENTES)))
    intentar("ONS ríos hasta Itaipú", fu.ons_postos, lambda r: [serie(k)(v) for k, v in r.items()], [], "ONS", "caudal del Ivaí y el Piquirí", lambda: ult("q_af_ivai_piquiri"))
    intentar("ANA Porto Murtinho", lambda: fu.ana("q_af_pantanal"), serie("q_af_pantanal"), ["q_af_pantanal"], "ANA", NOMBRES["q_af_pantanal"], lambda: ult("q_af_pantanal"))
    otras = ins.setdefault("respaldos", {})

    def respaldo(k, r):
        v = otras.get(k)
        otras[k] = {**(v or {}), **unir(v if v and v["source"] == r["source"] else None, r), "captured_at": sello}

    def de_yacyreta(r):
        for k, v in r.items():
            respaldo(k, v) if k in fu.RESPALDOS else serie(k)(v)

    trae = {"q_yacyreta_in": (lambda: fu.eby({t for t, _ in otras.get("q_yacyreta_in", {}).get("points", [])}), de_yacyreta),
            "h_posadas": (fu.encarnacion, lambda r: respaldo("h_posadas", r)), "q_andresito": (lambda: fu.ana("q_andresito"), lambda r: respaldo("q_andresito", r))}
    for k, (nombre, org) in fu.RESPALDOS.items():
        intentar(f"Respaldo {nombre}", *trae[k], [], org, NOMBRES[k], lambda k=k: (otras.get(k) or {}).get("points", [[None]])[-1][0])
        if k in otras:
            reg[-1]["compare"] = elegir(ins, k, ahora)

    def emitido(i):  # el pronóstico guardado trae 16 días desde que se emitió
        d = af["prevista"].get(i)
        return (date.fromisoformat(max(d)) - timedelta(days=15)).isoformat() if d else None

    af = ins.setdefault("lluvia_afluentes", {"medida": {}, "prevista": {}, "medida_at": None})
    vieja = not af["medida_at"] or (ahora - datetime.fromisoformat(af["medida_at"])).total_seconds() > 20 * 3600
    for sub in (s for r in leer(DATA / "subcuencas.json")["rios"].values() for s in r):
        intentar(f"Pronóstico de lluvia {sub['id']}", lambda s=sub: fu.lluvia_prevista(s), lambda d, s=sub: (af["prevista"].update({s["id"]: d}), af.update(prevista_at=sello)), [], "Open-Meteo", f"lluvia prevista en {sub['name']}",
                 lambda s=sub: emitido(s["id"]))
        if vieja:  # la NASA publica una vez por día
            intentar(f"Lluvia medida {sub['id']}", lambda s=sub: fu.lluvia_medida(s), lambda d, s=sub: af["medida"].update({s["id"]: d}), [], "NASA", f"lluvia caída en {sub['name']}",
                     lambda s=sub: max(af["medida"].get(s["id"]) or [None]))
    if vieja and af["medida"]:
        af["medida_at"] = sello
    ls = ins.setdefault("lluvia_servicios", {"mm": {}, "at": None})
    if not ls["at"] or (ahora - datetime.fromisoformat(ls["at"])).total_seconds() > 5 * 3600:  # los modelos salen cada 6 horas
        zz = servicios_lluvia.zonas()
        for k, nombre in (("noaa", "Lluvia NOAA"), ("noruega", "Lluvia MET Noruega"), ("smn", "Lluvia SMN")):
            intentar(nombre, lambda k=k: servicios_lluvia.SERVICIOS[k](zz, ahora, fu.bajar), lambda d, k=k: servicios_lluvia.sumar_captura(ls, k, d, ahora), [], servicios_lluvia.NOMBRE[k], "lluvia prevista por otro servicio",
                     lambda k=k: ls.get("at_by", {}).get(k, "")[:10] or None)
    intentar("Noticias", fu.noticias, lambda r: ins.update(noticias=r), [], "GDELT", "noticias", lambda: max((x["date"] for x in ins.get("noticias") or []), default=None))
    intentar("INA reporte", fu.ina_reporte, lambda r: ins.update(outlook_ina={**r, "captured_at": sello}), [], "INA", "reporte diario: qué espera el INA",
             lambda: ((ins.get("outlook_ina") or {}).get("at") or "")[:10] or None)
    intentar("INA pronóstico", fu.ina_pronostico, lambda r: ins.update(forecast_ina={**r, "captured_at": sello}), [], "INA", "pronóstico oficial de Corrientes",
             lambda: ((ins.get("forecast_ina") or {}).get("issued_at") or "")[:10] or None)
    for reg_ll in cal["rain"]["regions"]:
        intentar(f"Lluvia {reg_ll['id']}", lambda r=reg_ll: fu.lluvia(r),
                 lambda d, r=reg_ll: ins["rain"].update({r["id"]: {**d, "captured_at": sello}}), [], "Open-Meteo", f"lluvia en {reg_ll['name']}",
                 lambda r=reg_ll: (ins["rain"].get(r["id"]) or {}).get("captured_at", "")[:10] or None)
    # Respaldo de baja confianza: noticias cargadas a mano, solo donde no hay fuente oficial
    for n in leer(DATA / "noticias.json", []):
        s = ins["series"].get(n["series"])
        if not s or s["source"] == "noticia":
            ins["series"][n["series"]] = {**unir(s, {"points": [[n["at"], n["value"]]]}), "unit": "m", "source": "noticia",
                                          "url": n["url"], "captured_at": sello}
    return reg


def huella(estado):
    """Firma del contenido sin las horas de captura: define si vale la pena un commit."""
    def limpiar(o):
        if isinstance(o, dict):
            return {k: limpiar(v) for k, v in o.items() if k not in ("generated_at", "captured_at", "publication_lag_h", "fetch_log", "url", "rain_at")}
        return [limpiar(x) for x in o] if isinstance(o, list) else o
    return hashlib.sha256(json.dumps(limpiar(estado), sort_keys=True).encode()).hexdigest()


def validar(estado):
    import jsonschema
    jsonschema.validate(estado, leer(RAIZ / "schema" / "estado_parana.schema.json"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--ahora", help="fecha ISO para recalcular un momento pasado")
    a = ap.parse_args()
    ahora = datetime.fromisoformat(a.ahora).astimezone(ART) if a.ahora else datetime.now(ART)
    ins, cal = leer(DATA / "insumos.json"), leer(DATA / "calibracion.json")
    if a.offline:
        reg, modo = [], "inicial"
    else:
        reg = actualizar(ins, cal, ahora)
        cuenta = [r for r in reg if r["used"]]
        bien = sum(r["ok"] for r in cuenta)
        modo = "en_vivo" if bien == len(cuenta) else "parcial" if bien else "respaldo"
    dicho = leer(PUBLICADO)
    if dicho is None:  # la primera vez: lo que ya quedó guardado de los días anteriores
        for p in sorted((DATA / "history").glob("*.json")):
            dicho = publicados.agregar(dicho, leer(p))
    nuevo = construir(ins, cal, ahora, modo, reg, publicado=dicho)
    if not a.offline:
        servicios_lluvia.guardar(ins, ahora)
    validar(nuevo)
    anterior = leer(DATA / "estado_parana.json")
    for r in reg:
        print(("ok    " if r["ok"] else "FALLÓ ") + r["name"] + (f": {r['error']}" if r["error"] else ""))
    # Igual se guarda si lo publicado ya tiene horas: la hora de la última revisión es la que mira el aviso de atraso
    if anterior and huella(anterior) == huella(nuevo) and ahora - datetime.fromisoformat(anterior["generated_at"]) < timedelta(hours=REGLAS["vista"]["atraso_horas"] / 2):
        print("Sin cambios: no se escribe nada.")
        return
    guardar(DATA / "insumos.json", ins)
    guardar(DATA / "estado_parana.json", nuevo)
    if not a.offline:  # rehacer la cuenta sin red no es publicar: lo que ya se dijo no se toca
        guardar(DATA / "history" / f"{ahora.date()}.json", nuevo)
        publicados.escribir(PUBLICADO, publicados.agregar(dicho, nuevo))
    print(f"Actualizado ({modo}): Corrientes {nuevo['headline']['level_m']} m")


if __name__ == "__main__":
    main()
