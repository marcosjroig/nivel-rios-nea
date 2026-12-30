"""Conectores: cada función trae UNA fuente o falla con un error claro. Los parsers son puros."""
from __future__ import annotations

import html
import json
import re
import time
import unicodedata
import urllib.request
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import reporte_ina
from motor import ART
from reglas import REGLAS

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
    # Los ríos Bermejo (El Colorado) y Pilcomayo (Misión La Paz). OJO: 35887 y 35888 se llaman "Puerto Bermejo" y "Puerto Pilcomayo", pero son caudales del Paraguay
    "h_bermejo": (26506, "m", 0, 20), "h_pilcomayo": (37849, "m", 0, 20),
    "q_andresito": (26605, "m3/s", 0, 50000), "q_clorinda": (26652, "m3/s", 0, 40000),
}
# Escalas que se leen por estación. El id se confirma contra el nombre en cada corrida.
INA_ESTACIONES = {
    # Escalas de Prefectura Naval: la misma lectura que la media diaria, pero sale el mismo día y no al siguiente
    "h_corrientes": ("Corrientes", 19, -2, 12), "h_formosa": ("Puerto Formosa", 57, -3, 14), "h_clorinda": ("Puerto Pilcomayo", 55, -3, 13),
    "h_posadas": ("Posadas", 14, -2, 16), "h_itaibate": ("Itá Ibaté", 16, -2, 13),
    "h_itati": ("Itatí", 17, -2, 13), "h_paso_patria": ("Paso de la Patria", 18, -2, 13),
    "h_iguazu": ("Puerto Iguazú", 9, 0, 50),
}


HORA_COMPROBADA = ("corrientes", "itati", "clorinda")  # el INA les pone 0 h a todas; en Formosa no es cierto y en las demás no hay con qué comprobarlo (docs/METODO.md)
CIUDADES_INA = ("corrientes", "paso_patria", "itati", "posadas", "formosa", "clorinda", "iguazu")  # y Puerto Iguazú, que está en el mapa


def en_vivo():
    """Lo que la página necesita para pedirle al INA la última altura sin esperar una corrida. Series y límites salen de INA_ESTACIONES: se cambian ahí y en ningún otro lado."""
    v = REGLAS["altura_directa"]
    return {"url": f"{A5}/obs/puntual/observaciones", "every_min": v["cada_min"], "retry_min": v["si_falla_min"], "wait_s": v["espera_s"],
            "series": {k: {"id": s, "min": lo, "max": hi, "jump_m": REGLAS["salto_imposible_m"].get(k, REGLAS["salto_imposible_m"]["otros"]), "hour_ok": k in HORA_COMPROBADA} for k in CIUDADES_INA for _, s, lo, hi in [INA_ESTACIONES["h_" + k]]}}


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", s or "") if not unicodedata.combining(c)).upper().strip()


SIN_CUPO = {}  # sitio: aviso. Open-Meteo rechaza por exceso de pedidos (429): no se le insiste más en esa vuelta


def bajar(url, timeout=40, intentos=3):
    sitio = url.split("/")[2]
    if sitio in SIN_CUPO:
        raise RuntimeError(SIN_CUPO[sitio])
    for n in range(intentos):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except Exception as e:  # red: se reintenta y al final se informa
            error = e
            if getattr(e, "code", None) == 429 and url.startswith(METEO):
                SIN_CUPO[sitio] = "Open-Meteo rechazó el pedido por exceso (429): se sigue con otro servicio o con el último dato"
                raise RuntimeError(SIN_CUPO[sitio]) from e
            if n < intentos - 1:
                time.sleep(2 * (n + 1))
    raise RuntimeError(f"{url.split('?')[0]}: {error}")


ARGENTINA = ZoneInfo("America/Argentina/Buenos_Aires")  # con los horarios de verano de antes: sin eso, las lecturas de 0 h de esos veranos caen en el día anterior


def _iso(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(ARGENTINA).isoformat(timespec="minutes")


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


def ina_altura(clave):
    """La escala; si no responde, la media diaria del mismo puerto, que llega un día después."""
    try:
        return ina_estacion(clave)
    except Exception:
        if clave not in INA_DIARIAS:
            raise
        return ina_diaria(clave)


def ina_estacion(clave, dias=45):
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


# Un dato que ya tenemos, buscado en otro lado: serie -> (nombre para el registro, organismo). Cuándo reemplaza al nuestro: REGLAS.md, "Dos fuentes del mismo dato"
RESPALDOS = {"q_yacyreta_in": ("Yacyretá, sitio de la represa", "EBY"), "h_posadas": ("Posadas, medido en Encarnación", "DMH"), "q_andresito": ("Iguazú, medido en las Cataratas", "ANA")}


def encarnacion():
    """La orilla paraguaya frente a Posadas: misma escala, la lee la Armada o la ANNP y la publica la DMH."""
    pts = {}
    for n in (1, 2):
        pts.update(parse_dmh(bajar(f"{DMH}2000086297&page={n}").decode("utf-8", "replace"), "Encarnación", -2, 16))
    return {"unit": "m", "source": "dmh", "url": f"{DMH}2000086297", "points": [list(x) for x in sorted(pts.items())]}


EBY = "https://www.eby.gov.py/category/nivelembalse/"
# Lo que publica la represa cada mañana: clave -> (unidad, mínimo y máximo creíbles)
EBY_DATOS = {"q_yacyreta_in": ("m3/s", 2000, 90000), "q_yacyreta_spill": ("m3/s", 0, 90000), "h_lago_yacyreta": ("m", 74, 85)}


def parse_eby_lista(pagina):
    """{fecha: enlace} de los resúmenes diarios que muestra la página de Yacyretá."""
    r = {f"{a}-{m}-{d}": u for u, d, m, a in re.findall(r'href="(https://www\.eby\.gov\.py/[^"/]*resumen-ejecutivo-n-\d+-(\d\d)-(\d\d)-(\d{4})[^"/]*/)"', pagina)}
    if not r:
        raise ValueError("Yacyretá no muestra resúmenes diarios")
    return r


def parse_eby(pagina, fecha):
    """Un resumen diario: lo que entra a la represa (cálculo de la EBY para ese día), lo que sueltan los dos vertederos y el nivel del lago. {clave: valor}"""
    t = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", pagina))).split())
    a, m, d = fecha.split("-")
    if not re.search(rf"<title>[^<]*/{d}-{m}-{a}\b", pagina):  # solo el título: al costado la página nombra también otros días
        raise ValueError(f"el resumen de Yacyretá no es el del {d}/{m}")

    def uno(patron):
        x = re.search(patron, t, re.I)
        return float(x[1].replace(".", "").replace(",", ".")) if x else None

    q = r"[^.]{0,60}?(\d{1,2}\.?\d{3}|\d{1,3}) ?m"
    ppal, ana = uno(r"Brazo Principal:" + q), uno(r"Brazo Añ[aá] ?Cu[aá]:" + q)
    lago = re.search(r"Nivel de Hoy[^=]{0,20}= ?(\d\d[.,]\d+)", t)
    v = {"q_yacyreta_in": uno(r"pronosticado para la fecha de hoy es de" + q), "q_yacyreta_spill": None if ppal is None or ana is None else ppal + ana,
         "h_lago_yacyreta": float(lago[1].replace(",", ".")) if lago else None}
    v = {k: x for k, x in v.items() if x is not None and EBY_DATOS[k][1] <= x <= EBY_DATOS[k][2]}
    if not v:
        raise ValueError("el resumen de Yacyretá no trae datos que se entiendan")
    return v


def eby(ya=(), cuantos=10):
    """Resúmenes que todavía no tenemos (siempre se relee el último, por si lo corrigen). {clave: serie}"""
    lista = parse_eby_lista(bajar(EBY).decode("utf-8", "replace"))
    dias, out, error = sorted(lista)[-cuantos:], {k: [] for k in EBY_DATOS}, None
    for f in dias:
        if f in ya and f != dias[-1]:
            continue
        try:
            for k, v in parse_eby(bajar(lista[f]).decode("utf-8", "replace"), f).items():
                out[k].append([f, v])
        except (ValueError, RuntimeError) as e:  # un día que no se entiende no tapa a los demás
            error = e
    if not any(out.values()):
        raise error
    return {k: {"unit": EBY_DATOS[k][0], "source": "eby", "url": EBY, "points": v} for k, v in out.items() if v}


ANA = "https://telemetriaws1.ana.gov.br/ServiceANA.asmx/DadosHidrometeorologicos"
# Estaciones de Brasil con caudal por hora: serie -> (código, máximo creíble en m³/s)
ANA_ESTACIONES = {"q_af_pantanal": (67100000, 15000), "q_andresito": (65992500, 50000)}


def parse_ana(xml, codigo, maximo, hoy, horas_minimas=18):
    """Promedio por día del caudal (Vazao). Se descartan hoy, que está incompleto, y los días con pocas horas."""
    dias = {}
    for b in re.findall(r"(?s)<DadosHidrometereologicos\b.*?</DadosHidrometereologicos>", xml):
        c = {k: v.strip() for k, v in re.findall(r"<(CodEstacao|DataHora|Vazao)>([^<]*)<", b)}
        if c.get("CodEstacao") != str(codigo) or not c.get("Vazao") or not 0 < float(c["Vazao"]) <= maximo:
            continue
        dias.setdefault(c["DataHora"][:10], {}).setdefault(c["DataHora"][11:13], []).append(float(c["Vazao"]))
    pts = [[d, round(sum(sum(v) / len(v) for v in h.values()) / len(h))] for d, h in sorted(dias.items()) if d < hoy and len(h) >= horas_minimas]
    if not pts:
        raise ValueError(f"la ANA no trae caudal de la estación {codigo}")
    return pts


def ana(clave, dias=20):
    codigo, maximo = ANA_ESTACIONES[clave]
    hoy = datetime.now(ART).date()
    url = f"{ANA}?codEstacao={codigo}&dataInicio={hoy - timedelta(days=dias):%d/%m/%Y}&dataFim={hoy:%d/%m/%Y}"
    return {"unit": "m3/s", "source": "ana", "url": url, "points": parse_ana(bajar(url, timeout=90).decode("utf-8", "replace"), codigo, maximo, hoy.isoformat())}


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


# Última represa de cada afluente brasileño: lo que sale de ahí es lo que el afluente entrega al Paraná.
# Porto Primavera es del Paraná mismo, la última antes de Itaipú: ya trae adentro el Paranaíba, el Grande y el Tietê, y no se suma con ellos.
# El Tietê se mide en Nova Avanhandava: en Três Irmãos, la siguiente, un canal lleva parte del agua a Ilha Solteira
ONS_AFLUENTES = {"paranaiba": "SAO SIMAO", "grande": "A. VERMELHA", "tiete": "N. AVANHANDAVA", "paranapanema": "ROSANA", "iguazu": "SALTO CAXIAS", "porto_primavera": "PORTO PRIMAVERA"}
_ons = {}


def _ons_texto():
    return _ons_anual(ONS, datetime.now(ART).date())


def _ons_anual(plantilla, hoy):
    """(dirección, texto) del archivo del año. Hasta febrero suma el del año anterior: el 1/1 el nuevo todavía no existe o trae un solo día."""
    url, otra = (plantilla.format(y=hoy.year - n) for n in (0, 1))
    if url not in _ons:
        partes, error = [], None
        for u in ([otra, url] if hoy.month <= 2 else [url]):
            try:
                partes.append(bajar(u, timeout=180).decode("utf-8", "replace").lstrip("\ufeff").strip())
            except RuntimeError as e:
                error = e
        if not partes:
            raise error
        cab = partes[0].split("\n", 1)[0].strip()
        if any(p.split("\n", 1)[0].strip() != cab for p in partes):
            partes = partes[-1:]  # cambió el formato de un año a otro: vale el último
        _ons[url] = "\n".join([partes[0], *(p.split("\n", 1)[1] for p in partes[1:] if "\n" in p)])
    return url, _ons[url]


POSTOS = "https://ons-aws-prod-opendata.s3.amazonaws.com/dataset/grandezas_fluviometricas_di/GRANDEZAS_FLUVIOMETRICAS_{y}.csv"
# Ríos medidos entre Porto Primavera e Itaipú: código -> serie
ONS_POSTOS = {"64693000": "q_ivai", "64831000": "q_piquiri", "64617000": "q_ivinhema", "64715001": "q_amambai", "64725000": "q_iguatemi"}


def parse_postos(texto, ultimos=45):
    """Caudal medio por día de esos ríos, y la suma Ivaí + Piquirí los días en que están los dos. {serie: puntos}. El archivo no viene en orden."""
    filas = texto.lstrip("\ufeff").splitlines()
    cab = [c.strip().lower() for c in filas[0].split(";")]
    c, f, q = (cab.index(x) for x in ("id_postofluv", "din_medicao", "val_vazaomedia"))
    out = {}
    for linea in filas[1:]:
        p = linea.split(";")
        k = ONS_POSTOS.get(p[c].strip())
        if k and len(p) == len(cab) and p[q].strip() and 0 < float(p[q]) <= 20000:
            out.setdefault(k, {})[p[f].strip()[:10]] = round(float(p[q]))
    if not out:
        raise ValueError("la ONS no trae los ríos entre Porto Primavera e Itaipú")
    a, b = out.get("q_ivai", {}), out.get("q_piquiri", {})
    if a.keys() & b.keys():
        out["q_af_ivai_piquiri"] = {d: a[d] + b[d] for d in a.keys() & b.keys()}
    return {k: [list(x) for x in sorted(v.items())][-ultimos:] for k, v in out.items()}


def ons_postos():
    url, txt = _ons_anual(POSTOS, datetime.now(ART).date())
    return {k: {"unit": "m3/s", "points": v, "source": "ons", "url": url} for k, v in parse_postos(txt).items()}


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
