#!/usr/bin/env python3
"""¿Sirve un simulador con el pasado? El río de cada día con la lluvia que cayó, desde esa misma fecha, en cada uno de los otros años. Necesita numpy y pandas. Escribe data/simulador.json. Un minuto.

Se compara contra el margen que ya usa la página (errores de otras temporadas con lluvia típica), en los mismos días de río alto:
  - solo lluvia: el rango que dejan los otros años, sin el error de la cuenta. Es lo que se ve si se cuenta "en 45 de 45 veranos bajaría".
  - lluvia y error: a cada año simulado se le suma el error que la cuenta tuvo, en otras temporadas, sabiendo la lluvia que iba a caer. El error con lluvia típica no: contaría la lluvia dos veces.
Siempre sin la temporada probada ni las dos vecinas: ni en los pesos, ni en los años simulados, ni en los errores. Entra a la página solo si gana."""
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

import calibrar_lluvia as C
import lluvia as W
import medir_certeza as M

PLAZOS, ANIOS = (7, 10, 14, 30), range(1981, 2026)
_tipica, _Ajuste = C.tipica, C.Ajuste
IX = C.H.index


def de_otro(anio):
    """lluvia(g, k): la que cayó en los k días siguientes a la misma fecha de 'anio'."""
    f = pd.DatetimeIndex([pd.Timestamp(anio, d.month, min(d.day, 28) if d.month == 2 else d.day) for d in IX])
    return lambda g, k: pd.Series(C.cayo(g, k).reindex(f).values, IX)


def guardar(memo):
    def una(*a):
        k = (a[0]["propio"], tuple(a[1]), *a[2:])
        if k not in memo:
            memo[k] = _Ajuste(*a)
        return memo[k]
    return una


def ciudad(c):
    m = C.MODELO[c]
    n, C.Ajuste = W.nombres(m), guardar({})
    con = W.con_caudales(m) if m.get("caudales") else n
    dias = (C.completos(n) & (C.H[c] > m["evac_m"] - 1)).values
    ks, t, h, Y = np.array(PLAZOS) - 1, C.ANIO[dias], C.H[c].values[dias], M.realidad(C.A[c], dias)

    def con_lluvia(f):
        C.tipica = f
        return M.caminos(m, con, dias)[:, ks]
    base, sabiendo = con_lluvia(_tipica), con_lluvia(C.cayo)
    S = np.array([con_lluvia(de_otro(a)) for a in ANIOS])
    Y = Y[:, ks]
    dia = IX[dias]
    temp = np.array([[a + (d.month >= 7) for d in dia] for a in ANIOS])  # temporada de cada año simulado
    out = {}
    for j, k in enumerate(PLAZOS):
        y, b, E, F = Y[:, j], base[:, j], (Y - base)[:, j], (Y - sabiendo)[:, j]
        filas = []
        for a in np.unique(t):
            otros, yo = abs(t - a) > 1, np.flatnonzero((t == a) & np.isfinite(y))
            if not len(yo) or len(np.unique(t[otros & np.isfinite(E)])) < 8:
                continue
            p = np.linspace(.01, .99, 50)
            e, f = (M.cuantiles(x[otros], t[otros], p) for x in (E, F))
            for i in yo:
                s = S[(abs(temp[:, i] - a) > 1), i, j]
                s = s[np.isfinite(s)]
                todo = (s[:, None] + f[None]).ravel()
                fila = [a]
                for x in (b[i] + e, s, todo):
                    lo, hi = np.quantile(x, (.1, .9))
                    fila += [lo - .005 <= y[i] <= hi + .005, hi - lo, ((x < h[i]).mean() - (y[i] < h[i])) ** 2, (x < h[i]).mean() >= .995, (x < h[i]).mean() >= .995 and y[i] >= h[i]]
                filas.append(fila)
        z = pd.DataFrame(filas)
        if z.empty:
            continue
        g = z.astype(float).groupby(0).mean().mean()
        out[str(k)] = {"days": len(z), "seasons": int(z[0].nunique())} | {n: {"in_range_pct": round(100 * g[q]), "width_cm": round(100 * g[q + 1]), "miss2": round(g[q + 2], 3)} for n, q in (("page", 1), ("only_rain", 6), ("rain_and_error", 11))}
        out[str(k)]["only_rain"]["said_all_fall_days"], out[str(k)]["only_rain"]["and_did_not_pct"] = int(z[9].sum()), round(100 * float(z[10].sum() / max(1, z[9].sum())))
    return c, out


def main():
    with ProcessPoolExecutor(4) as ex:
        r = dict(ex.map(ciudad, C.MODELO))
    for c, x in r.items():
        for k, v in x.items():
            print(c, k, v)
    (C.D / "simulador.json").write_text(json.dumps({"note": "Generado por scripts/medir_simulador.py. in_range_pct: cuántas veces lo que pasó cayó en el rango que prometía 80. width_cm: ancho del rango. miss2: error de la chance de estar más bajo que hoy (menos es mejor). No está en la página", "rivers": r}, ensure_ascii=False, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    main()
