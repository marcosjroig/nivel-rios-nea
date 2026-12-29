"""Conectores: cada función trae UNA fuente o falla con un error claro. Los parsers son puros."""
from __future__ import annotations

import json
import re
import time
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone

import reporte_ina
from motor import ART

UA = {"User-Agent": "nivel-rios-nea (proyecto comunitario sin fines de lucro)", "Accept": "*/*"}
A5 = "https://alerta.ina.gob.ar/a5"
WFS = ("https://alerta.ina.gob.ar/geoserver/ows?service=WFS&version=1.0.0&request=GetFeature"
       "&typeName=public2:last_prono_public_by_var&outputFormat=application/json")
REPORTE = A5 + "/diario/reporte_diario"
DMH = "https://www.meteorologia.gov.py/nivel-rio/vermas_convencional.php?code="
DMH_PUERTOS = {"asuncion": (2000086218, "Asunción", -3, 13), "concepcion": (2000086134, "Concepción", -3, 13), "rosario": (2000086183, "Rosario", -3, 13)}
ONS = "https://ons-aws-prod-opendata.s3.amazonaws.com/dataset/dados_hidrologicos_di/DADOS_HIDROLOGICOS_RES_{y}.csv"
METEO = "https://api.open-meteo.com/v1/forecast"

# Series de medias diarias del INA: clave -> (id, unidad, mínimo y máximo creíbles)
INA_DIARIAS = {
    "h_corrientes": (26261, "m", -2, 12), "h_formosa": (26299, "m", -3, 14),
    "h_clorinda": (26297, "m", -3, 13), "h_posadas": (26256, "m", -2, 16), "h_itaibate": (26258, "m", -2, 13),
    "q_yacyreta_out": (26685, "m3/s", 0, 90000), "q_yacyreta_in": (26684, "m3/s", 0, 90000),
    "q_andresito": (26605, "m3/s", 0, 50000), "q_clorinda": (26652, "m3/s", 0, 40000),
}
# Escalas que se leen por estación. El id se confirma contra el nombre en cada corrida.
INA_ESTACIONES = {
    "h_itati": ("Itatí", 17, -2, 13), "h_paso_patria": ("Paso de la Patria", 18, -2, 13),
    "h_iguazu": ("Puerto Iguazú", None, 0, 50),
}


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if not unicodedata.combining(c)).upper().strip()


def bajar(url, timeout=40, intentos=3):
    for n in range(intentos):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except Exception as e:  # red: se reintenta y al final se informa
            error = e
            if n < intentos - 1:
                time.sleep(2 * (n + 1))
    raise RuntimeError(f"{url.split('?')[0]}: {error}")


def _iso(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(ART).isoformat(timespec="minutes")


def parse_observaciones(js, minimo, maximo):
    """La a5 responde una lista, o un objeto con 'observaciones'. Descarta valores imposibles."""
    obs = js.get("observaciones") if isinstance(js, dict) else js
    if not isinstance(obs, list):
        raise ValueError("la respuesta del INA no trae observaciones")
    pts = sorted({_iso(o["timestart"]): round(float(o["valor"]), 2) for o in obs
                  if o.get("valor") is not None and minimo <= float(o["valor"]) <= maximo}.items())
    if not pts:
        raise ValueError("el INA no devolvió valores válidos")
    return [list(p) for p in pts]


def _ventana(dias):
    hoy = datetime.now(timezone.utc)
    return f"timestart={(hoy - timedelta(days=dias)).date()}&timeend={(hoy + timedelta(days=2)).date()}"


def ina_diaria(clave, dias=45):
    sid, unidad, lo, hi = INA_DIARIAS[clave]
    url = f"{A5}/obs/puntual/observaciones?series_id={sid}&{_ventana(dias)}"
    return {"unit": unidad, "points": parse_observaciones(json.loads(bajar(url)), lo, hi), "source": "ina_a5", "url": url}


def parse_estacion(js, nombre, lo, hi):
    est = js.get("estacion") or {}
    if norm(est.get("nombre")) != norm(nombre):
        raise ValueError(f"la serie es de '{est.get('nombre')}', no de '{nombre}'")
    return {"points": parse_observaciones(js, lo, hi), "alert_m": est.get("nivel_alerta"),
            "evac_m": est.get("nivel_evacuacion"), "datum_masl": est.get("cero_ign")}


def buscar_serie(nombre):
    js = json.loads(bajar(f"{A5}/obs/puntual/series?format=geojson&var_id=2"))
    for f in js.get("features", []):
        p = f.get("properties", {})
        if norm(p.get("nombre")) == norm(nombre) and p.get("proc_id") in (1, None):
            return p["id"]
    raise ValueError(f"no hay serie de altura para '{nombre}'")


def ina_estacion(clave, dias=30):
    nombre, sid, lo, hi = INA_ESTACIONES[clave]
    for intento in (sid, None):
        try:
            s = intento or buscar_serie(nombre)
            url = f"{A5}/obs/puntual/series/{s}?{_ventana(dias)}"
            r = parse_estacion(json.loads(bajar(url)), nombre, lo, hi)
            return {"unit": "m", "source": "ina_a5", "url": url, **r}
        except ValueError:
            if intento is None:
                raise
    raise AssertionError


def parse_pronostico(js, estacion="Corrientes"):
    for ft in js.get("features", []):
        p = ft.get("properties", {})
        if p.get("estacion_nombre") != estacion or p.get("var_abrev") != "altura":
            continue
        ts = p.get("timeseries")
        ts = json.loads(ts) if isinstance(ts, str) else ts or []
        por = {}
        for t, v, tipo in ts:
            por.setdefault(_iso(t)[:10], {})[tipo] = round(float(v), 2)
        pts = [{"date": f, "low_m": d.get("inferior"), "level_m": d["medio"], "high_m": d.get("superior")}
               for f, d in sorted(por.items()) if "medio" in d]
        if pts:
            return {"issued_at": _iso(p["fecha_emision"]), "points": pts, "source": "ina_prono", "url": WFS}
    raise ValueError(f"no hay pronóstico del INA para {estacion}")


def parse_dmh(pagina, localidad, lo, hi):
    """Tabla 'Niveles observados' de la Dirección de Meteorología e Hidrología de Paraguay: una altura por día, sin hora."""
    if not re.search(r"Localidad:\s*" + re.escape(localidad) + r"\s*<", pagina):
        raise ValueError(f"la página de Paraguay no es la de {localidad}")
    pts = {f"{a}-{m}-{d}": float(v.replace(",", ".")) for d, m, a, v in
           re.findall(r"(\d\d)-(\d\d)-(\d{4})\s*(?:<[^>]+>\s*)+(-?\d+[.,]\d+)\s*m\b", pagina)}
    pts = {k: v for k, v in pts.items() if lo <= v <= hi}
    if not pts:
        raise ValueError(f"Paraguay no publicó alturas de {localidad}")
    return pts


def dmh(puerto, paginas=3):
    """Trae 15 días por página: alcanza con 3 para el último mes y medio."""
    codigo, nombre, lo, hi = DMH_PUERTOS[puerto]
    pts = {}
    for n in range(1, paginas + 1):
        pts.update(parse_dmh(bajar(f"{DMH}{codigo}&page={n}").decode("utf-8", "replace"), nombre, lo, hi))
    return {"unit": "m", "source": "dmh", "url": f"{DMH}{codigo}", "points": [list(x) for x in sorted(pts.items())]}


def ina_reporte():
    return reporte_ina.leer(bajar(REPORTE).decode("utf-8", "replace"))


def ina_pronostico():
    return parse_pronostico(json.loads(bajar(WFS)))


def parse_ons(texto, embalse="ITAIPU", ultimos=45):
    filas = texto.lstrip("\ufeff").splitlines()
    cab = [c.strip().lower() for c in filas[0].split(";")]
    campos = {"q_itaipu_in": "val_vazaoafluente", "q_itaipu_out": "val_vazaodefluente",
              "q_itaipu_turb": "val_vazaoturbinada", "q_itaipu_spill": "val_vazaovertida"}
    inom, ifec = cab.index("nom_reservatorio"), cab.index("din_instante")
    out = {k: {} for k in campos}
    for linea in filas[1:]:
        p = linea.split(";")
        if len(p) < len(cab) or norm(p[inom]) != embalse:
            continue
        for k, c in campos.items():
            if c in cab and p[cab.index(c)].strip():
                out[k][p[ifec][:10]] = round(float(p[cab.index(c)].replace(",", ".")))
    if not out["q_itaipu_out"]:
        raise ValueError(f"la ONS no trae datos de {embalse}")
    return {k: [list(x) for x in sorted(v.items())][-ultimos:] for k, v in out.items() if v}


# Última represa de cada afluente brasileño: lo que sale de ahí es lo que el afluente entrega al Paraná
ONS_AFLUENTES = {"paranaiba": "SAO SIMAO", "grande": "A. VERMELHA", "tiete": "TRES IRMAOS", "paranapanema": "ROSANA", "iguazu": "SALTO CAXIAS"}
_ons = {}


def _ons_texto():
    url = ONS.format(y=datetime.now(ART).year)
    if url not in _ons:
        _ons[url] = bajar(url, timeout=180).decode("utf-8", "replace")
    return url, _ons[url]


def ons_afluentes():
    url, txt = _ons_texto()
    out = {}
    for k, emb in ONS_AFLUENTES.items():
        try:
            out["q_af_" + k] = {"unit": "m3/s", "points": parse_ons(txt, emb)["q_itaipu_out"], "source": "ons", "url": url}
        except (ValueError, KeyError):
            continue
    if not out:
        raise ValueError("la ONS no trae los afluentes")
    return out


def ons_itaipu():
    url, txt = _ons_texto()
    datos = parse_ons(txt)
    return {k: {"unit": "m3/s", "points": v, "source": "ons", "url": url} for k, v in datos.items()}


def parse_lluvia(js):
    """Promedia los puntos de una región. 14 días pasados + hoy + 3 de pronóstico."""
    js = js if isinstance(js, list) else [js]
    n = len(js[0]["daily"]["time"])

    def media(campo, i):
        v = [x["daily"][campo][i] for x in js if x["daily"][campo][i] is not None]
        if not v:
            raise ValueError("Open-Meteo no trae la lluvia de algún día")  # un día sin dato no es un día seco
        return sum(v) / len(v)

    mm = [media("precipitation_sum", i) for i in range(n)]
    hoy = n - 4
    prob = [x["daily"]["precipitation_probability_max"][hoy] for x in js]
    return {"daily_mm": [round(x, 1) for x in mm[:hoy]], "last5_mm": round(sum(mm[hoy - 5:hoy])),
            "prob_today": round(sum(p or 0 for p in prob) / len(prob)), "next3_mm": round(sum(mm[hoy + 1:]))}


def lluvia(region):
    lat = ",".join(str(p[0]) for p in region["points"])
    lon = ",".join(str(p[1]) for p in region["points"])
    url = (f"{METEO}?latitude={lat}&longitude={lon}&daily=precipitation_sum,precipitation_probability_max"
           "&past_days=14&forecast_days=4&timezone=America%2FArgentina%2FBuenos_Aires")
    return {**parse_lluvia(json.loads(bajar(url))), "source": "open_meteo", "url": url}


POWER = "https://power.larc.nasa.gov/api/temporal/daily/point?parameters=PRECTOTCORR&community=AG&format=JSON"


def lluvia_medida(sub, dias=135):
    """mm por día de un afluente en los últimos meses (NASA POWER, la misma fuente que la historia). {fecha: mm}"""
    hoy = datetime.now(ART).date()
    acc = {}
    for lat, lon in sub["points"]:
        js = json.loads(bajar(f"{POWER}&latitude={lat}&longitude={lon}&start={hoy - timedelta(days=dias):%Y%m%d}&end={hoy:%Y%m%d}", timeout=120))
        for k, v in js["properties"]["parameter"]["PRECTOTCORR"].items():
            if v >= 0:
                acc.setdefault(f"{k[:4]}-{k[4:6]}-{k[6:]}", []).append(v)
    if len(acc) < 60:
        raise ValueError("NASA POWER devolvió pocos días")
    return {k: round(sum(v) / len(v), 1) for k, v in sorted(acc.items())}


def lluvia_prevista(sub):
    """mm por día de un afluente: últimos 10 días y 16 de pronóstico (Open-Meteo). {fecha: mm}"""
    lat, lon = (",".join(str(p[i]) for p in sub["points"]) for i in (0, 1))
    js = json.loads(bajar(f"{METEO}?latitude={lat}&longitude={lon}&daily=precipitation_sum&past_days=10&forecast_days=16&timezone=America%2FArgentina%2FBuenos_Aires"))
    js = js if isinstance(js, list) else [js]
    out = {}
    for i, f in enumerate(js[0]["daily"]["time"]):
        v = [x["daily"]["precipitation_sum"][i] for x in js if x["daily"]["precipitation_sum"][i] is not None]
        if v:
            out[f] = round(sum(v) / len(v), 1)
    return out


GDELT = ("https://api.gdeltproject.org/api/v2/doc/doc?query=%28%22rio%20Parana%22%20OR%20%22rio%20Paraguay%22%29%20crecida%20sourcecountry%3AAR"
         "&mode=artlist&maxrecords=25&timespan=3d&sort=datedesc&format=json")


def parse_noticias(js, maximo=6):
    out, vistos = [], set()
    for a in js.get("articles", []):
        t = " ".join((a.get("title") or "").split())
        if not t or not str(a.get("url", "")).startswith("https://") or norm(t)[:50] in vistos:
            continue
        vistos.add(norm(t)[:50])
        d = a.get("seendate", "")
        out.append({"title": t[:160], "url": a["url"], "site": a.get("domain"), "date": f"{d[:4]}-{d[4:6]}-{d[6:8]}"})
    return out[:maximo]


def noticias():
    r = parse_noticias(json.loads(bajar(GDELT, timeout=60)))
    if not r:
        raise ValueError("sin noticias en los últimos 3 días")
    return r
