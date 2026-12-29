#!/usr/bin/env python3
"""Prueba la estimación parado en CADA día de río alto, sin saber si ese día era el pico. Necesita numpy y pandas.

Cada temporada se estima sin mirar sus datos ni los de las vecinas, y con la lluvia futura DESCONOCIDA (la típica de El Niño).
Compara la cuenta de antes (historia desde el pico + lluvia por grupos) con la de ahora. Escribe data/prueba_diaria.json, de donde
salen el ancho de la sombra y la frase "Cuánto creerle". Un día cuenta si están todos los datos de las dos cuentas.
"""
import json
from datetime import date

import numpy as np
import pandas as pd

import bajada as B
import calibrar_lluvia as C
from cuenca import peso_lluvia
from reglas import REGLAS

KS = (3, 7, 10, 14, 21, 30, 45, 60)
anio = lambda d: d.year + (d.month >= 7)  # noqa: E731


def caminos(lev, X, evac, grupos, dias, tope=None):
    """{día: cambio en cm por día, 0..120}, con el modelo ajustado sin esa temporada ni las vecinas."""
    out, cache, filas = {}, {}, X.loc[dias].to_dict("index")
    for t in dias:
        a = anio(t)
        if a not in cache:
            cache[a] = {k: C.ajustar(lev, X, k, evac, grupos, (C.ANIO < a - 1) | (C.ANIO > a + 1)) for k in C.KS}
        out[t] = (C.camino(0.0, filas[t], cache[a], t, tope=tope)) * 100
    return out


def main():
    ev, sal = C.leer("crecidas.json")["rivers"], {"nota": "Generado por scripts/backtest_diario.py", "rivers": {}}
    for rio, (evac, grupos, habitual) in C.RIOS.items():
        lev = C.H[rio].interpolate(limit=4, limit_area="inside")
        F = C.matriz(lev, grupos, rio)
        Xs = {"grupos": F}
        if rio == "corrientes":
            Xs |= {"afluentes": C.matriz_afluentes(lev, F), "caudales": C.matriz_caudales(lev, F)[0]}
        ok = (lev >= evac - 1) & (lev.index < "2026-11-01")
        for X in Xs.values():
            ok &= X.notna().all(axis=1)
        dias = list(lev.index[ok])
        tope = REGLAS["tope_dato_raro"][rio]
        cam = {n: caminos(lev, X, evac, grupos, dias, None if n == "grupos" else tope) for n, X in Xs.items()}
        con_tope = caminos(lev, F, evac, grupos, dias, tope) if tope and rio != "corrientes" else cam["grupos"]
        filas = []
        for t in dias:
            h, a = float(lev[t]), anio(t)
            otras = [e for e in ev[rio]["events"] if abs(anio(date.fromisoformat(e["peak_date"])) - a) > 1]
            cur = [B.escalar(e, h, habitual) for e in B.con_peso(B.parecidas(otras, h), bool(C.ONI[t] >= .5))]
            hist = np.array([B.cuantil([c[d] for c in cur if c[d] is not None], .5) for d in range(121)])
            viejo = C.peso_lluvia(rio, h - evac)
            antes = viejo * cam["grupos"][t] + (1 - viejo) * hist
            if rio == "corrientes":
                w = np.array([peso_lluvia("parana", 0)(d) for d in range(121)])
                ahora = w * (cam["afluentes"][t] + cam["caudales"][t]) / 2 + (1 - w) * hist
            else:
                ahora = viejo * con_tope[t] + (1 - viejo) * hist
            for k in KS:
                q = lev.get(t + pd.Timedelta(days=k))
                if q is not None and q == q:
                    filas += [{"a": a, "k": k, "caso": "before", "e": antes[k] - (q - h) * 100}, {"a": a, "k": k, "caso": "now", "e": ahora[k] - (q - h) * 100}]
        T, res = pd.DataFrame(filas), {}
        for caso, x in T.groupby("caso"):
            res[caso] = {"seasons": int(x.a.nunique()), "days": int((x.k == 7).sum()), "from": str(dias[0].date()), "cm": {}}
            for k, g in x.groupby("k"):  # cada temporada pesa igual, dure lo que dure
                orden = g.assign(m=g.e.abs(), w=1 / g.groupby("a").e.transform("size")).sort_values("m")
                m80 = orden.m[orden.w.cumsum() >= .8 * orden.w.sum()].iloc[0]
                res[caso]["cm"][str(k)] = {"error": round(float(g.e.abs().groupby(g.a).mean().mean())), "bias": round(float(g.e.groupby(g.a).mean().mean())), "margin": round(float(m80))}
        sal["rivers"][rio] = res
        for caso in ("before", "now"):
            print(rio, caso, {k: v for k, v in res[caso].items() if k != "cm"}, {k: tuple(v.values()) for k, v in res[caso]["cm"].items()})
    (C.D / "prueba_diaria.json").write_text(json.dumps(sal, ensure_ascii=False, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    main()
