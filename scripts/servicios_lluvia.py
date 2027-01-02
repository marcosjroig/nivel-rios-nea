"""Control de la lluvia prevista: la comparamos con otros servicios y decimos la chance de que llueva. Python puro.

  NOAA (Estados Unidos)   modelo GFS, recortado a nuestra zona: 2 kB por pedido
  MET Noruega             pronóstico por lugar; para Sudamérica usa el modelo europeo
  SMN (Argentina)         milímetros cada 3 horas en sus estaciones, 5 días. Se muestra; no entra en la chance porque no hay pronósticos viejos para probarlo
La chance sale del promedio de NOAA y MET Noruega con la receta de data/prob_lluvia.json, medida contra lo que llovió (scripts/medir_lluvia.py).
Los milímetros que se muestran son ese mismo promedio: erró menos que cada uno por separado.
La cuenta de la altura usa Open-Meteo. Si Open-Meteo falla más de un día, los primeros 7 días salen de acá (para_la_cuenta) y se dice.
"""
from __future__ import annotations

import io
import json
import math
import re
import struct
import time
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from motor import ART
from reglas import REGLAS

DATA = Path(__file__).resolve().parent.parent / "data"
leer = lambda n: json.loads((DATA / n).read_text("utf-8"))  # noqa: E731
DIAS = 7
NOAA = ("https://nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p50.pl?dir=%2Fgfs.{c:%Y%m%d}%2F{c:%H}%2Fatmos&file=gfs.t{c:%H}z.pgrb2full.0p50.f{h:03d}"
        "&var_APCP=on&lev_surface=on&subregion=&toplat=-14&leftlon=-68&rightlon=-44&bottomlat=-30")
NORUEGA = "https://api.met.no/weatherapi/locationforecast/2.0/compact?lat={}&lon={}"
SMN = "https://ssl.smn.gob.ar/dpd/zipopendata.php?dato=pron5d"
ESTACION = {"local": "CORRIENTES_AERO", "local_posadas": "POSADAS_AERO", "local_formosa": "FORMOSA_AERO"}  # solo donde hay estación en la ciudad
NOMBRE = {"open_meteo": "Open-Meteo", "noaa": "NOAA (Estados Unidos)", "noruega": "MET Noruega (modelo europeo)", "smn": "SMN (Argentina)"}


def zonas():
    """{zona: puntos}: las de la sección de lluvia y los 14 afluentes."""
    return {**{r["id"]: r["points"] for r in leer("calibracion.json")["rain"]["regions"]}, **{s["id"] if s["id"] != "iguazu" else "iguazu_afluente": s["points"] for r in leer("subcuencas.json")["rios"].values() for s in r}}


# ------------------------------------------------------------ lectores
def _signo(b):
    v = int.from_bytes(b, "big")
    return -(v & ((1 << (8 * len(b) - 1)) - 1)) if v >> (8 * len(b) - 1) else v


def leer_grib2(b):
    """{(desde, hasta) en horas: función (lat, lon) -> mm}. Solo entiende el formato simple que manda NOMADS; con otro, falla y lo dice."""
    out, i = {}, 0
    if b[:4] != b"GRIB":
        raise ValueError("la NOAA no mandó un mapa")
    while i < len(b):
        fin, j, s = i + int.from_bytes(b[i + 8:i + 16], "big"), i + 16, {}
        if b[i:i + 4] != b"GRIB" or fin > len(b):
            raise ValueError("el mapa de la NOAA llegó cortado")
        while b[j:j + 4] != b"7777":
            n = int.from_bytes(b[j:j + 4], "big")
            s[b[j + 4]] = b[j:j + n]
            j += n
        g, p, r = s[3], s[4], s[5]
        if (int.from_bytes(g[12:14], "big"), int.from_bytes(r[9:11], "big"), s[6][5]) != (0, 0, 255) or g[71] != 64 or p[9:11] != b"\x01\x08":
            raise ValueError("la NOAA cambió el formato del mapa")
        ni, nj = struct.unpack(">II", g[30:38])
        la, lo, d = _signo(g[46:50]) / 1e6, int.from_bytes(g[50:54], "big") / 1e6, int.from_bytes(g[63:67], "big") / 1e6
        ref, e, dec, bits = struct.unpack(">f", r[11:15])[0], _signo(r[15:17]), _signo(r[17:19]), r[19]
        todo, largo = int.from_bytes(s[7][5:], "big"), 8 * (len(s[7]) - 5)
        u = {1: 1, 11: 6, 12: 12, 2: 24}
        ini = int.from_bytes(p[18:22], "big") * u[p[17]]
        dura = int.from_bytes(p[49:53], "big") * u[p[48]]

        def valor(lat, lon, la=la, lo=lo, d=d, ni=ni, nj=nj, ref=ref, e=e, dec=dec, bits=bits, todo=todo, largo=largo):
            y, x = round((lat - la) / d), round(((lon - lo) % 360) / d)
            if not (0 <= y < nj and 0 <= x < ni):
                raise ValueError("un punto queda fuera del mapa")
            k = (todo >> (largo - bits * (y * ni + x + 1))) & ((1 << bits) - 1) if bits else 0
            return (ref + k * 2.0 ** e) / 10.0 ** dec
        out[ini, ini + dura] = valor
        i = fin
    return out


def _medianoches(ahora):
    """Las DIAS + 1 medianoches de Argentina desde mañana, en UTC."""
    m = datetime.combine(ahora.astimezone(ART).date() + timedelta(days=1), datetime.min.time(), ART).astimezone(timezone.utc)
    return [m + timedelta(days=k) for k in range(DIAS + 1)]


def _por_dia(ahora, v):
    m = ahora.astimezone(ART).date() + timedelta(days=1)
    return {(m + timedelta(days=k)).isoformat(): round(x, 1) for k, x in enumerate(v)}


def noaa(zz, ahora, bajar):
    """Usa la última corrida completa. Cada mapa trae el total desde que empezó: se restan dos medianoches seguidas."""
    noches, u = _medianoches(ahora), ahora.astimezone(timezone.utc)
    c, error = u.replace(hour=u.hour // 6 * 6, minute=0, second=0, microsecond=0), None
    for _ in range(4):
        try:
            tot = []
            for n in reversed(noches):  # el plazo más largo es lo último que se publica: si está, están todos
                h = round((n - c).total_seconds() / 3600)
                x = next((f for (a, b), f in leer_grib2(bajar(NOAA.format(c=c, h=h), 40, 1)).items() if (a, b) == (0, h)), None)
                if x is None:
                    raise ValueError("falta el total acumulado")
                tot.insert(0, x)
            media = lambda f, pp: sum(f(*p) for p in pp) / len(pp)  # noqa: E731
            return {z: _por_dia(ahora, [max(0.0, media(b, pp) - media(a, pp)) for a, b in zip(tot, tot[1:])]) for z, pp in zz.items()}
        except Exception as e:
            error, c = e, c - timedelta(hours=6)
    raise RuntimeError(f"NOAA: {error}")


def parse_noruega(js, ahora):
    noches, v, fin = _medianoches(ahora), [0.0] * DIAS, None
    for x in js["properties"]["timeseries"]:
        t = datetime.fromisoformat(x["time"].replace("Z", "+00:00"))
        if fin and t < fin:
            continue
        for campo, h in (("next_1_hours", 1), ("next_6_hours", 6)):
            if campo in x["data"]:
                k = ((t + timedelta(hours=h / 2)) - noches[0]) // timedelta(days=1)
                if 0 <= k < DIAS:
                    v[k] += x["data"][campo]["details"]["precipitation_amount"]
                fin = t + timedelta(hours=h)
                break
    if fin is None or fin < noches[-1] - timedelta(hours=6):
        raise ValueError("MET Noruega no llega a 7 días")
    return v


def noruega(zz, ahora, bajar):
    puntos = {}
    for p in {tuple(p) for pp in zz.values() for p in pp}:
        puntos[p] = parse_noruega(json.loads(bajar(NORUEGA.format(*p), 40, 2)), ahora)
        time.sleep(0.1)  # piden no pasar de 20 pedidos por segundo
    return {z: _por_dia(ahora, [sum(puntos[tuple(p)][k] for p in pp) / len(pp) for k in range(DIAS)]) for z, pp in zz.items()}


def parse_smn(txt):
    """{estación: {fecha: mm}}, solo los días que traen sus 8 horarios."""
    mes, out, est = dict(zip("ENE FEB MAR ABR MAY JUN JUL AGO SEP OCT NOV DIC".split(), range(1, 13))), {}, None
    for x in txt.splitlines():
        m = re.match(r"\s*(\d\d)/([A-Z]{3})/(\d{4}) \d\dHs\.\s.*?(-?\d+\.\d+)\s*$", x)
        if m and est:
            out[est].setdefault(date(int(m[3]), mes[m[2]], int(m[1])).isoformat(), []).append(float(m[4]))
        elif re.match(r"\s*[A-ZÑ][A-ZÑ0-9_.()]+\s*$", x):
            est = x.strip()
            out[est] = {}
    out = {e: {d: round(sum(v), 1) for d, v in dd.items() if len(v) == 8} for e, dd in out.items()}
    if not any(out.values()):
        raise ValueError("el SMN cambió el formato del pronóstico")
    return out


def smn(zz, ahora, bajar):
    z = zipfile.ZipFile(io.BytesIO(bajar(SMN, 40, 2)))
    nombre = next(i for i in z.infolist() if i.filename.endswith(".txt"))
    if nombre.file_size > 5_000_000:
        raise ValueError("el archivo del SMN es demasiado grande")
    e = parse_smn(z.read(nombre).decode("utf-8", "replace"))
    return {k: e[v] for k, v in ESTACION.items() if k in zz and e.get(v)}


SERVICIOS = {"noaa": noaa, "noruega": noruega, "smn": smn}


# ------------------------------------------------------------ qué decimos
def suma(dias, desde: date, n):
    """mm de los n días desde 'desde', o None si falta alguno: un día sin dato no es un día seco."""
    v = [(dias or {}).get((desde + timedelta(days=k)).isoformat()) for k in range(n)]
    return None if None in v else sum(v)


def habitual(tabla, hoy: date):
    """Frecuencia histórica para la época: 12 valores, uno a mitad de cada mes, unidos con rectas."""
    x = hoy.month - 1 + (hoy.day - 15) / 30.4
    a = math.floor(x)
    return tabla[a % 12] + (tabla[(a + 1) % 12] - tabla[a % 12]) * (x - a)


def chance(mm, habitual_, receta):
    p = min(0.99, max(0.01, habitual_))
    a, b, c = receta
    return 1 / (1 + math.exp(-(a + b * math.sqrt(max(0.0, mm)) + c * math.log(p / (1 - p)))))


def redondo(p, tope=95):
    return min(tope, max(5, 5 * round(20 * p)))


def categoria(mm):
    c = REGLAS["vista"]["lluvia_3_dias_mm"]
    return "mucha" if mm >= c["mucha"] else "algo" if mm >= c["algo"] else "poca"


def coinciden(mm):
    """Dicen lo mismo si todos caen en poca, algo o mucha, o si entre el que más y el que menos hay 15 mm o menos. None: hay uno solo."""
    mm = list(mm)
    return None if len(mm) < 2 else len({categoria(v) for v in mm}) == 1 or max(mm) - min(mm) <= REGLAS["vista"]["lluvia_3_dias_mm"]["algo"]


def vigentes(ins, ahora):
    """{servicio: {zona: {fecha: mm}}} sin los que llevan más de 'dato_viejo_horas' sin renovarse. Cada servicio tiene su propia hora: si uno falla, los otros no lo rejuvenecen."""
    s = ins.get("lluvia_servicios") or {}
    al_dia = lambda k: (t := s.get("at_by", {}).get(k) or s.get("at")) and (ahora - datetime.fromisoformat(t)).total_seconds() <= REGLAS["dato_viejo_horas"] * 3600  # noqa: E731
    return {k: v for k, v in s.get("mm", {}).items() if al_dia(k)}


def toca_pedir(at, ahora):
    """Los modelos salen cada 6 horas. Si cambió el día se pide igual: lo de ayer no llega al séptimo día y la lluvia desaparecía de la página hasta la mañana."""
    t = at and datetime.fromisoformat(at).astimezone(ART)
    return not t or (ahora - t).total_seconds() > 5 * 3600 or t.date() != ahora.astimezone(ART).date()


def sumar_captura(ls, k, mm, ahora):
    """Guarda lo nuevo de un servicio y conserva lo que preveía para los últimos 10 días: sirve si falta algún día."""
    desde, hoy = ((ahora.astimezone(ART).date() - timedelta(days=n)).isoformat() for n in (10, 0))
    vieja = ls["mm"].get(k, {})
    ls["mm"][k] = {z: {**{d: v for d, v in vieja.get(z, {}).items() if desde <= d <= hoy}, **dd} for z, dd in mm.items()}
    ls.setdefault("at_by", {})[k] = ls["at"] = ahora.isoformat(timespec="minutes")


def en_palabras(x, dias, corte):
    """Lo que se muestra de una zona, en una frase: cuánto, entre cuánto y cuánto dan los servicios, y la chance medida."""
    if x["best_mm"] is None:
        return None
    t = f"Unos {x['best_mm']} mm en {dias} días." if x["best_mm"] else f"Casi nada en {dias} días."
    if len(x["mm"]) > 1:
        t += f" Los servicios dan entre {x['low_mm']} y {x['high_mm']} mm." if x["high_mm"] > x["low_mm"] else " Todos los servicios dan lo mismo."
    k, u = ("much_pct", corte["mucha"]) if x["much_pct"] is not None and (x["much_pct"] >= 20 or x["best_mm"] >= corte["mucha"]) else ("some_pct", corte["algo"])
    if x[k] is not None:
        t += f" Chance de {'lluvia fuerte (' if k == 'much_pct' else ''}{u} mm o más{')' if k == 'much_pct' else ''}: {x[k]} %" + (" o menos." if x[k] == 5 else " o más." if x[k] == 95 else ".")
    return t


def para_la_cuenta(ins, ahora):
    """La lluvia prevista que entra en la cuenta de la altura. Devuelve (lluvia_afluentes, {used, issued, text}).
    Manda Open-Meteo mientras sea de hoy o de ayer. Si es más vieja, en ese afluente van 7 días del promedio de NOAA y MET Noruega (o el que haya) y después lo típico del mes."""
    af = ins.get("lluvia_afluentes") or {"medida": {}, "prevista": {}}
    hoy, s = ahora.astimezone(ART).date(), vigentes(ins, ahora)
    prevista, usado, emitida = dict(af["prevista"]), set(), []
    for i in (x["id"] for r in leer("subcuencas.json")["rios"].values() for x in r):
        om = af["prevista"].get(i) or {}
        e = date.fromisoformat(max(om)) - timedelta(days=15) if om else None  # trae 16 días contando el que se emitió
        if e:
            emitida.append(e)
        if e and e >= hoy - timedelta(days=1):
            usado.add("open_meteo")
            continue
        z = "iguazu_afluente" if i == "iguazu" else i
        otros = {k: s[k][z] for k in ("noaa", "noruega") if s.get(k, {}).get(z)}
        dias = sorted({d for v in otros.values() for d in v})
        prom = {d: round(sum(x) / len(x), 1) for d in dias if (x := [v[d] for v in otros.values() if d in v])}
        prevista[i] = {**{d: v for d, v in om.items() if d <= hoy.isoformat()}, **prom}
        if hoy.isoformat() not in prevista[i] and prom:  # sin este día la cuenta no puede unir ayer con mañana
            prevista[i][hoy.isoformat()] = prom[min(prom)]
        usado |= set(otros) or {"tipica"}
    vieja = min(emitida, default=None)
    texto = None
    if vieja and usado == {"open_meteo"} and vieja < hoy:
        texto = "Open-Meteo no respondió hoy: usamos su lluvia prevista de ayer."
    elif usado - {"open_meteo"}:
        cual = " y ".join(NOMBRE[k] for k in ("noaa", "noruega") if k in usado)
        texto = "Open-Meteo no responde" + (f" (su último dato es del {vieja.day}/{vieja.month})" if vieja else "") + (f": la lluvia de los primeros 7 días sale de {cual}, y después suponemos la típica del mes." if cual else ": usamos la lluvia típica del mes.")
    return {**af, "prevista": prevista}, {"used": sorted(usado), "issued": vieja and vieja.isoformat(), "text": texto}


def revisar(ins, ahora, prob=None):
    """Para cada zona, a 3 y 7 días desde mañana: qué dice cada servicio, si coinciden y qué chance hay. Lo que falta va en null; nunca se inventa."""
    prob = prob or leer("prob_lluvia.json")
    s, corte = vigentes(ins, ahora), REGLAS["vista"]["lluvia_3_dias_mm"]
    desde = ahora.astimezone(ART).date() + timedelta(days=1)
    regiones = {r["id"] for r in leer("calibracion.json")["rain"]["regions"]}
    af, out = (ins.get("lluvia_afluentes") or {}).get("prevista", {}), {}
    for z in zonas():
        fila = {}
        for n in (3, DIAS):
            mm = {k: suma(s.get(k, {}).get(z), desde, n) for k in SERVICIOS}
            r = ins.get("rain", {}).get(z)
            if z in regiones:  # Open-Meteo trae solo 3 días para estas zonas, contados desde el día de la captura
                mm["open_meteo"] = r["next3_mm"] if n == 3 and r and r["captured_at"][:10] == (desde - timedelta(days=1)).isoformat() else None
            else:
                mm["open_meteo"] = suma(af.get("iguazu" if z == "iguazu_afluente" else z), desde, n)
            mm = {k: round(v) for k in NOMBRE if (v := mm.get(k)) is not None}
            base = [suma(s.get(k, {}).get(z), desde, n) for k in ("noaa", "noruega")]
            hay = [v for v in base if v is not None]
            cual = None if not hay else "promedio" if len(hay) == 2 else "noaa" if base[1] is None else "noruega"
            by = [k for k, v in zip(("noaa", "noruega"), base) if v is not None] or [k for k in ("open_meteo",) if k in mm]
            x = {"mm": mm, "agree": coinciden(mm.values()), "best_mm": round(sum(hay) / len(hay)) if hay else mm.get("open_meteo"), "best_by": by,
                 "low_mm": min(mm.values(), default=None), "high_mm": max(mm.values(), default=None)}
            for nombre, u in (("some", corte["algo"]), ("much", corte["mucha"])):
                k = f"{n}_{u}"
                h = habitual(prob["historia"][z][k], desde) if z in prob["historia"] and k in prob["historia"][z] else None
                sirve = cual and h is not None and k in prob["sirve"].get(z, [])
                x[nombre + "_pct"] = redondo(chance(sum(hay) / len(hay), h, prob["recetas"][cual][k]), prob["tope"][k]) if sirve else None
                x[nombre + "_usual_pct"] = None if h is None else round(100 * h)
            x["text"] = en_palabras(x, n, corte)
            fila[str(n)] = x
        out[z] = fila
    return {"from": desde.isoformat(), "cuts_mm": corte, "captured_at": (ins.get("lluvia_servicios") or {}).get("at"), "names": NOMBRE, "zones": out}


def guardar(ins, ahora, ruta=None):
    """Una foto por día de lo que cada servicio preveía: sin esto no se puede medir después cuánto acierta el que usa la página."""
    ruta = ruta or DATA / "lluvia_prevista_guardada.json"
    todo = json.loads(ruta.read_text("utf-8")) if ruta.exists() else {"nota": "Generado por scripts/servicios_lluvia.py. mm por día previstos, desde el día siguiente a cada fecha", "dias": {}}
    hoy = ahora.astimezone(ART).date()
    if hoy.isoformat() in todo["dias"]:
        return False
    s = (ins.get("lluvia_servicios") or {})
    foto = {k: v for k, v in s.get("mm", {}).items() if (s.get("at_by", {}).get(k) or s.get("at") or "")[:10] == hoy.isoformat()}
    af = ins.get("lluvia_afluentes") or {}
    if (af.get("prevista_at") or "")[:10] == hoy.isoformat():
        foto["open_meteo"] = af["prevista"]
    lista = lambda dd: [dd.get((hoy + timedelta(days=k)).isoformat()) for k in range(1, 1 + sum(d > hoy.isoformat() for d in dd))]  # noqa: E731
    foto = {k: {z: lista(dd) for z, dd in v.items()} for k, v in foto.items()}
    if not foto:
        return False
    todo["dias"][hoy.isoformat()] = foto
    ruta.write_text(json.dumps(todo, ensure_ascii=False, separators=(",", ":")).replace('"},"20', '"},\n"20') + "\n", "utf-8")
    return True
