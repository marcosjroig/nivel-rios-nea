#!/usr/bin/env python3
"""Qué lluvia se PREVEÍA en crecidas pasadas: pronósticos viejos de NOAA (GEFS), para probar la cuenta con lo que se sabía ese día.

Escribe data/aprendizaje_prevista.json: mm por día (1 = mañana ... 15) de cada grupo de afluentes, en cada día de río alto.
  2000-2019  GEFS v12 reforecast, una corrida de control por día (noaa-gefs-retrospective)
  2023-2026  promedio de la corrida de las 00 UTC (noaa-gefs-pds)
Los dos son públicos y sin clave. Lee mapas del mundo entero y guarda solo los puntos de data/subcuencas.json: no deja nada más en el disco.
Necesita numpy, pandas y eccodes. Unos 15 minutos si se empieza de cero; si se corta, sigue donde quedó.
"""
import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import eccodes
import numpy as np
import pandas as pd

import calibrar_lluvia as C
import lluvia as W

SALIDA = C.D / "aprendizaje_prevista.json"
VIEJO = "https://noaa-gefs-retrospective.s3.amazonaws.com/GEFSv12/reforecast/{d:%Y}/{d:%Y%m%d}00/c00/Days%3A{tramo}/apcp_sfc_{d:%Y%m%d}00_c00.grib2"
NUEVO = "https://noaa-gefs-pds.s3.amazonaws.com/gefs.{d:%Y%m%d}/00/atmos/pgrb2ap5/geavg.t00z.pgrb2a.0p50.f{h:03d}"
SUB = [s for r in C.leer("subcuencas.json")["rios"].values() for s in r]
PUNTOS = [p for s in SUB for p in s["points"]]


def bajar(url, tramo=None, intentos=4):
    for n in range(intentos):
        try:
            q = urllib.request.Request(url, headers={"Range": f"bytes={tramo[0]}-{tramo[1]}"} if tramo else {})
            return urllib.request.urlopen(q, timeout=60).read()
        except Exception as e:
            error = e
    raise error


def puntos(mensaje):
    """(hora final, mm en cada punto) de un mapa. Promedia las 9 celdas de alrededor."""
    h = eccodes.codes_new_from_message(mensaje)
    ini, fin = (int(x) for x in eccodes.codes_get(h, "stepRange").split("-"))
    ni, nj, arriba, paso = (eccodes.codes_get(h, k) for k in ("Ni", "Nj", "latitudeOfFirstGridPointInDegrees", "iDirectionIncrementInDegrees"))
    v = eccodes.codes_get_values(h).reshape(nj, ni)
    eccodes.codes_release(h)
    assert fin - ini == 6
    ij = [(round((arriba - la) / paso), round((lo % 360) / paso)) for la, lo in PUNTOS]
    return fin, [float(v[y - 1:y + 2, x - 1:x + 2].mean()) for y, x in ij]


def indice(url):
    return [x.split(":") for x in bajar(url + ".idx").decode().splitlines()]


def mapas(d):
    if d.year < 2020:
        for tramo in ("1-10", "10-35" if d.dayofweek == 2 else "10-16"):  # los miércoles la corrida es más larga
            url = VIEJO.format(d=d, tramo=tramo)
            L, todo = indice(url), bajar(url)
            for i, x in enumerate(L):
                a, b, u = re.match(r"(\d+)-(\d+) (hour|day)", x[5]).groups()
                f = 24 if u == "day" else 1
                if (int(b) - int(a)) * f == 6 and int(b) * f <= 384:
                    yield todo[int(x[1]):int(L[i + 1][1]) if i + 1 < len(L) else None]
    else:
        for h in range(6, 385, 6):
            url = NUEVO.format(d=d, h=h)
            L = indice(url)
            i = next(i for i, x in enumerate(L) if x[3] == "APCP")
            yield bajar(url, (L[i][1], int(L[i + 1][1]) - 1 if i + 1 < len(L) else ""))


def corrida(d):
    """{grupo: 15 valores}. La corrida es de las 00 UTC del día d: las primeras 24 h son ese día y no cuentan."""
    M, n = np.zeros((16, len(PUNTOS))), np.zeros(16)
    for m in mapas(d):
        fin, v = puntos(m)
        M[(fin - 1) // 24] += v
        n[(fin - 1) // 24] += 1
    assert (n == 4).all(), "faltan mapas"
    af, j = {}, 0
    for s in SUB:
        af[s["id"]] = M[1:, j:j + len(s["points"])].mean(1)
        j += len(s["points"])
    return {g: [round(float(x), 1) for x in sum(af[i] * C.areas[i] for i in ii) / sum(C.areas[i] for i in ii)] for g, ii in W.GRUPOS.items()}


def dias():
    alto = C.H.index[(C.H["corrientes"] >= 6) | (C.H["clorinda"] >= 5.5)]
    return [d for d in alto if (2000 <= d.year < 2020 and (d.dayofweek == 2 or d.dayofyear % 2 == 0) and d < pd.Timestamp("2019-12-20")) or d >= pd.Timestamp("2023-10-01")]


def main():
    sal = json.loads(SALIDA.read_text("utf-8")) if SALIDA.exists() else {
        "nota": "Generado por scripts/aprendizaje_prevista.py. mm por día previstos para los 15 días siguientes a cada fecha", "source": "NOAA GEFS (público)", "runs": {}}
    faltan = [d for d in dias() if str(d.date()) not in sal["runs"]]

    def una(d):
        try:
            return d, corrida(d)
        except Exception as e:
            print(d.date(), repr(e)[:100], flush=True)
            return d, None
    with ThreadPoolExecutor(5) as ex:
        for d, r in ex.map(una, faltan):
            if r:
                sal["runs"][str(d.date())] = r
    sal["runs"] = dict(sorted(sal["runs"].items()))
    SALIDA.write_text(json.dumps(sal, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(len(sal["runs"]), "días")


if __name__ == "__main__":
    main()
