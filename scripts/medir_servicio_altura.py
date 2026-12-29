#!/usr/bin/env python3
"""¿Con qué lluvia prevista erra menos la altura del río? Compara NOAA, el modelo europeo y su promedio en los MISMOS días. Necesita numpy y pandas. Medio minuto.

  python scripts/medir_servicio_altura.py          mide y escribe la parte "altura" de data/prob_lluvia.json

Usa data/pronosticos_viejos.json (lo que cada modelo preveía ese día) y la cuenta de la página, ajustada sin esa temporada ni las vecinas.
Del día 8 al 15 los tres llevan la lluvia de la NOAA: del europeo solo se guardaron 7 días. Así la única diferencia es la primera semana.
"""
import json

import numpy as np
import pandas as pd

import calibrar_lluvia as C
import lluvia as W
from medir_lluvia import VIEJOS

PLAZOS = (3, 7, 10, 14, 16, 21, 30)
SALIDA = C.D / "prob_lluvia.json"


def acumulada(tramos, k):
    """mm de los primeros k días. Dentro de cada tramo (1-3, 4-7, 8-15) se reparte parejo."""
    return sum(t * max(0, min(k, b) - a) / (b - a) for t, (a, b) in zip(tramos, ((0, 3), (3, 7), (7, 15))))


def previstas():
    """{servicio: {fecha: {grupo: [1-3, 4-7, 8-15]}}} en las fechas que tienen los dos modelos."""
    v = json.loads(VIEJOS.read_text("utf-8"))
    z = {("iguazu" if n == "iguazu_afluente" else n): i for i, n in enumerate(v["zonas"]) if n != "iguazu"}
    por = lambda r, g, j: sum(r[z[i]][j] * C.areas[i] for i in W.GRUPOS[g]) / sum(C.areas[i] for i in W.GRUPOS[g])  # noqa: E731
    out = {"noaa": {}, "europeo": {}, "promedio": {}}
    for d in v["europeo"].keys() & v["noaa"].keys():
        n, e = v["noaa"][d], v["europeo"][d]
        for g in W.GRUPOS:
            a, b = [por(n, g, j) for j in range(3)], [por(e, g, j) for j in range(2)]
            for k, x in (("noaa", a), ("europeo", [*b, a[2]]), ("promedio", [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, a[2]])):
                out[k].setdefault(pd.Timestamp(d), {})[g] = x
    return out


def main():
    P = previstas()
    dias = C.H.index.intersection(sorted(P["noaa"]))
    i = C.H.index.get_indexer(dias)
    sal = {"nota": "Error medio de la altura en cm con cada lluvia, mismos días, cada temporada pesa igual. dif: promedio menos el otro", "ciudades": {}}
    for ciudad, m in C.MODELO.items():
        cols, y = W.nombres(m), C.H[m["propio"]]
        h, real = y.values[i], C.A[m["propio"]]
        for k in PLAZOS:
            t0 = {c: C.tipica(c[2:], k) - C.tipica(c[2:], min(k, 15)) for c in cols if c.startswith("f:")}
            X = C.cuentas(m, cols, k, C.tipica).iloc[i]
            aj, yk = C.Ajuste(m, cols, k), real.shift(-k).values[i]
            E = {}
            for s in ("tipica", "llovio", *P, "respaldo"):
                V = X.copy()
                for c in t0:
                    g = c[2:]
                    if s == "respaldo":  # el promedio 7 días y después lo típico: lo que usa la página si Open-Meteo no responde
                        n = min(k, 7)
                        V[c] = [acumulada(P["promedio"][d][g], n) for d in dias] + (C.tipica(g, k) - C.tipica(g, n)).values[i]
                    elif s == "llovio":
                        V[c] = C.cayo(g, k).values[i]
                    elif s != "tipica":
                        V[c] = [acumulada(P[s][d][g], k) for d in dias] + t0[c].values[i]
                e = np.full(len(i), np.nan)
                for a in np.unique(C.ANIO[i]):
                    q = C.ANIO[i] == a
                    e[q] = C.estimar(V.values[q], cols, aj.sin((a - 1, a, a + 1)))
                E[s] = 100 * (h + e - yk)
            E = pd.DataFrame(E, index=dias)
            for zona, desde in (("alto", 1), ("todos", 3)):
                q = E.notna().all(axis=1).values & (h > m["evac_m"] - desde)
                if not q.any():
                    continue
                t = C.ANIO[i][q]
                T = E[q].abs().groupby(t).mean()
                r = {"cm": T.mean().round(1).to_dict(), "sesgo": E[q].groupby(t).mean().mean().round(1).to_dict(), "dias": int(q.sum()),
                     "por_temporada": {int(a): {"dias": int((t == a).sum()), **x.round(1).to_dict()} for a, x in T.iterrows()},
                     "cambio_medio_noaa_a_promedio": round(float((E.promedio - E.noaa)[q].abs().mean()), 1)}
                sal["ciudades"].setdefault(ciudad, {}).setdefault(str(k), {})[zona] = r
                print(f"{ciudad:12} {k:2}d {zona:5} {r['dias']:4} días {len(T)} temp", *(f"{n} {v:5.1f}" for n, v in r["cm"].items()))
    todo = json.loads(SALIDA.read_text("utf-8"))
    todo["altura"] = sal
    SALIDA.write_text(json.dumps(todo, ensure_ascii=False, separators=(",", ":")).replace('"medido"', '\n"medido"').replace('"altura"', '\n"altura"') + "\n", "utf-8")


if __name__ == "__main__":
    main()
