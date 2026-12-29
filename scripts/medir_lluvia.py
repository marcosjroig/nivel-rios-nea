#!/usr/bin/env python3
"""¿Cuánto acierta la lluvia prevista, y qué chance hay de que llueva? Escribe data/prob_lluvia.json. Necesita numpy y pandas.

  python scripts/medir_lluvia.py           mide con los pronósticos viejos ya guardados (data/pronosticos_viejos.json). Dos minutos
  python scripts/medir_lluvia.py --bajar   además vuelve a bajar esos pronósticos. Necesita eccodes; unos 10 minutos

Pronósticos viejos, públicos y sin clave: GFS de la NOAA (cada 2 días desde marzo de 2021) y el modelo europeo del ECMWF (desde marzo de 2024),
que es el que usa MET Noruega para esta zona. Lo que llovió: NASA POWER. Cada temporada se prueba con la receta aprendida en las otras.
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

import servicios_lluvia as S
from fuentes import POWER, bajar
from reglas import REGLAS

D = S.DATA
VIEJOS = D / "pronosticos_viejos.json"
TRAMOS = {"1-3": (1, 3), "4-7": (4, 7), "8-15": (8, 15)}
GFS = "https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{d:%Y%m%d}/00/atmos/gfs.t00z.pgrb2.0p50.f{h:03d}"
ECMWF = "https://storage.googleapis.com/ecmwf-open-data/{d:%Y%m%d}/00z/ifs/0p25/oper/{d:%Y%m%d}000000-{h}h-oper-fc."
ZONAS = S.zonas()
PUNTOS = [p for pp in ZONAS.values() for p in pp]
CORTES = REGLAS["vista"]["lluvia_3_dias_mm"]


def bajar_viejos():
    import time
    import urllib.request

    import eccodes

    def traer(u, tramo=None):
        for n in range(4):
            try:
                return urllib.request.urlopen(urllib.request.Request(u, headers={"Range": f"bytes={tramo[0]}-{tramo[1]}"} if tramo else {}), timeout=60).read()
            except Exception as e:
                error = e
                time.sleep(1 + n)
        raise error

    def mapa(b, paso, r, factor):
        m = eccodes.codes_new_from_message(b)
        ni, lo0 = eccodes.codes_get(m, "Ni"), eccodes.codes_get(m, "longitudeOfFirstGridPointInDegrees")
        v = eccodes.codes_get_values(m).reshape(-1, ni) * factor
        eccodes.codes_release(m)
        ij = [(round((90 - la) / paso), round(((lo - lo0) % 360) / paso)) for la, lo in PUNTOS]
        return [float(v[y - r:y + r + 1, x - r:x + r + 1].mean()) for y, x in ij]

    def gfs(d, h):
        u = GFS.format(d=d, h=h)
        x = [y.split(":") for y in traer(u + ".idx").decode().splitlines()]
        i = next(i for i, y in enumerate(x) if y[3] == "APCP" and y[5].startswith((f"0-{h // 24} day acc", f"0-{h} hour acc")))
        return mapa(traer(u, (x[i][1], int(x[i + 1][1]) - 1)), 0.5, 0, 1)

    def ecmwf(d, h):
        u = ECMWF.format(d=d, h=h)
        x = next(y for y in map(json.loads, traer(u + "index").decode().splitlines()) if y["param"] == "tp")
        return mapa(traer(u + "grib2", (x["_offset"], x["_offset"] + x["_length"] - 1)), 0.25, 1, 1000)

    def corrida(f, d, tramos):
        try:
            a = {h: np.array(f(d, 24 * h)) for h in sorted({x for k in tramos for x in (TRAMOS[k][0], TRAMOS[k][1] + 1)})}
        except Exception as e:
            print(d.date(), repr(e)[:80], flush=True)
            return None
        out, k = {}, 0
        for z, pp in ZONAS.items():
            out[z] = [round(max(0.0, float((a[TRAMOS[t][1] + 1] - a[TRAMOS[t][0]])[k:k + len(pp)].mean())), 1) for t in tramos]
            k += len(pp)
        return out

    dias = pd.date_range("2021-03-24", pd.Timestamp.today().normalize() - pd.Timedelta(days=2), freq="2D")
    sal = {"nota": "Generado por scripts/medir_lluvia.py --bajar. mm previstos por zona para los días 1-3, 4-7 y 8-15 (noaa) y 1-3 y 4-7 (europeo) después de cada fecha", "zonas": list(ZONAS)}
    for n, f, desde, tr in (("noaa", gfs, "2021-03-24", list(TRAMOS)), ("europeo", ecmwf, "2024-03-01", list(TRAMOS)[:2])):
        dd = [d for d in dias if d >= pd.Timestamp(desde)]
        with ThreadPoolExecutor(8) as ex:
            r = list(ex.map(lambda d: corrida(f, d, tr), dd))
        sal[n] = {str(d.date()): list(x.values()) for d, x in zip(dd, r) if x}
        print(n, len(sal[n]), "corridas", flush=True)
    VIEJOS.write_text(json.dumps(sal, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")


def llovio():
    """mm por día de cada zona, de la NASA, desde 1991."""
    fin = pd.Timestamp.today().normalize() - pd.Timedelta(days=2)
    P = {}
    for p in {tuple(p) for p in PUNTOS}:
        js = json.loads(bajar(f"{POWER}&latitude={p[0]}&longitude={p[1]}&start=19910101&end={fin:%Y%m%d}", timeout=180))
        P[p] = pd.Series(js["properties"]["parameter"]["PRECTOTCORR"])
    T = pd.DataFrame(P)
    T.columns = list(P)
    T.index = pd.to_datetime(T.index)
    T = T.where(T >= 0)
    return pd.DataFrame({z: T[[tuple(p) for p in pp]].mean(axis=1, skipna=False) for z, pp in ZONAS.items()})


def suma(s, a, b):
    return s.rolling(b - a + 1).sum().shift(-b)


def temporada(ix):
    return np.asarray(ix.year + (ix.month >= 7))


def frecuencia(v, cuando, fuera=None):
    """En qué parte de los años pasó, a 30 días o menos de cada fecha, sin la temporada que se prueba ni las vecinas."""
    dv, t, memo = np.minimum(v.index.dayofyear, 365), temporada(v.index), {}
    for d, a in zip(np.minimum(cuando.dayofyear, 365), [None] * len(cuando) if fuera is None else fuera):
        if (d, a) not in memo:
            dist = abs(dv - d)
            q = np.minimum(dist, 365 - dist) <= 30
            memo[d, a] = float(np.nanmean(v.values[q & (abs(t - a) > 1 if a is not None else True)]))
        yield memo[d, a]


def rasgos(mm, h):
    h = np.clip(h, .01, .99)
    return np.c_[np.ones(len(mm)), np.sqrt(mm), np.log(h / (1 - h))]


def aprender(X, y):
    b, R = np.zeros(3), np.diag([0.0, 1, 1])
    for _ in range(30):
        p = 1 / (1 + np.exp(-X @ b))
        b = b + np.linalg.solve(X.T @ (X * (p * (1 - p))[:, None]) + R, X.T @ (y - p) - R @ b)
    return b


def main():
    if "--bajar" in sys.argv:
        bajar_viejos()
    V, L = json.loads(VIEJOS.read_text("utf-8")), llovio()
    F = {n: {z: pd.DataFrame([r[i] for r in V[n].values()], pd.to_datetime(list(V[n]))) for i, z in enumerate(V["zonas"])} for n in ("noaa", "europeo")}
    F["promedio"] = {z: ((F["noaa"][z][[0, 1]] + F["europeo"][z]) / 2).dropna() for z in F["noaa"]}
    sal = {"nota": "Generado por scripts/medir_lluvia.py", "recetas": {k: {} for k in ("noaa", "noruega", "promedio")}, "historia": {z: {} for z in ZONAS}, "sirve": {z: [] for z in ZONAS}, "tope": {},
           "medido": {"desde": min(V["noaa"]), "hasta": max(V["noaa"]), "corridas": {n: len(V[n]) for n in ("noaa", "europeo")}, "chance": {}, "milimetros": {}}}

    print("Error medio en mm (y correlación) contra lo que llovió; al lado, suponer lo normal del mes")
    for z in ZONAS:
        for j, (n, (a, b)) in enumerate(TRAMOS.items()):
            o = suma(L[z], a, b)
            normal = o.groupby(o.index.month).mean()
            fila = {}
            for k in F:
                if j not in F[k][z]:
                    continue
                x = F[k][z][j]
                y = o.reindex(x.index)
                q = y.notna()
                c = np.array(normal[x.index.month])
                fila[k] = {"error": round(float(abs(x - y)[q].mean()), 1), "error_normal": round(float(abs(c - y)[q].mean()), 1), "cayo": round(float(y[q].mean()), 1), "dijo": round(float(x[q].mean()), 1),
                           "corr": round(float(np.corrcoef((x - c)[q], (y - c)[q])[0, 1]), 2)}
            sal["medido"]["milimetros"].setdefault(z, {})[n] = fila
            if "promedio" in fila:
                print(f"  {z:20} {n:4}", *(f"{k} {v['error']:5.1f} ({v['corr']:.2f})" for k, v in fila.items()), f"normal {fila['promedio']['error_normal']:5.1f}")
            elif fila:
                print(f"  {z:20} {n:4} noaa {fila['noaa']['error']:5.1f} ({fila['noaa']['corr']:.2f}) normal {fila['noaa']['error_normal']:5.1f}")

    quince = pd.DatetimeIndex([f"2023-{m:02d}-15" for m in range(1, 13)])
    for n, (b, tr) in {"3": (3, [0]), "7": (7, [0, 1])}.items():
        for u in (CORTES["algo"], CORTES["mucha"]):
            clave, paso = f"{n}_{u}", {}
            for z in ZONAS:
                s = suma(L[z], 1, b)
                paso[z] = (s >= u).astype(float).where(s.notna())
                sal["historia"][z][clave] = [round(x, 3) for x in frecuencia(paso[z], quince)]
            for k in F:
                T = []
                for z in ZONAS:
                    x = F[k][z][tr].sum(axis=1)
                    y = paso[z].reindex(x.index)
                    x, y = x[y.notna()], y[y.notna()]
                    t = temporada(x.index)
                    T.append(pd.DataFrame({"z": z, "x": x.values, "y": y.values, "h": list(frecuencia(paso[z], x.index, t)), "t": t}))
                T = pd.concat(T, ignore_index=True)
                X, y, p = rasgos(T.x.values, T.h.values), T.y.values, np.empty(len(T))
                sal["recetas"]["noruega" if k == "europeo" else k][clave] = [round(float(v), 4) for v in aprender(X, y)]
                for t in T.t.unique():
                    q = (T.t == t).values
                    p[q] = 1 / (1 + np.exp(-X[q] @ aprender(X[~q], y[~q])))
                T["p2"], T["h2"] = (p - y) ** 2, (T.h - y) ** 2
                por = T.groupby("z")[["p2", "h2"]].mean()
                grupos = [[round(100 * float(p[q].mean())), round(100 * float(y[q].mean())), int(q.sum()), int(T.t[q].nunique())] for a, c in ((0, .1), (.1, .35), (.35, .65), (.65, .9), (.9, 1.01)) if (q := (p >= a) & (p < c)).sum() >= 20]
                m = sal["medido"]["chance"].setdefault(clave, {})[k] = {"brier": round(float(T.p2.mean()), 3), "brier_historia": round(float(T.h2.mean()), 3), "dijo_paso_dias_temporadas": grupos}
                print(clave, k, m)
                if k == "promedio":
                    # Se muestra donde le gana a la frecuencia histórica por 5 % o más, y hasta la chance más alta que se cumplió con 15 puntos de diferencia o menos
                    for z in por.index[por.p2 < .95 * por.h2]:
                        sal["sirve"][z].append(clave)
                    mal = [g[0] for g in grupos if abs(g[0] - g[1]) > REGLAS["certeza"]["desvio_maximo_de_la_chance_pct"]]
                    sal["tope"][clave] = 95 if not mal else 65 if min(mal) > 65 else 0
    vieja = json.loads((D / "prob_lluvia.json").read_text("utf-8")) if (D / "prob_lluvia.json").exists() else {}
    if "altura" in vieja:  # la escribe medir_servicio_altura.py
        sal["altura"] = vieja["altura"]
    (D / "prob_lluvia.json").write_text(json.dumps(sal, ensure_ascii=False, separators=(",", ":")).replace('"medido"', '\n"medido"') + "\n", "utf-8")


if __name__ == "__main__":
    main()
