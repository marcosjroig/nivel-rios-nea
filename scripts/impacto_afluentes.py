#!/usr/bin/env python3
"""¿Qué hace el río en Corrientes y en Clorinda cuando llueve muy fuerte en cada afluente? Necesita numpy y pandas.

Toma los 5 días más lluviosos de cada afluente desde 1981 (el 1 % mayor, separados 20 días) y mira cuánto cambió el río desde antes
de la lluvia, contra lo típico de ese mes. Lo mismo con el caudal de los ríos de Brasil desde 2000 (2 % mayor).
Suele llover en varios afluentes a la vez: el número dice qué pasó, no cuánta agua puso cada uno. Escribe data/impacto_afluentes.json.
"""
import json

import numpy as np
import pandas as pd

import calibrar_lluvia as C


def eventos(s, parte):
    sel = []
    for t in s.dropna().sort_values(ascending=False).index[:int(s.notna().sum() * parte)]:
        if all(abs((t - x).days) > 20 for x in sel):
            sel.append(t)
    return sel


def medir(cambio, tipico, sel):
    r = np.array([cambio.loc[t].values - tipico.loc[t.month].values for t in sel if t in cambio.index])
    med = np.nanmedian(r, axis=0)
    d = int(np.argmax(med))
    v = r[:, d][~np.isnan(r[:, d])]
    return {"cases": len(v), "cm": round(float(med[d])), "days": d, "rose_pct": round(float((v > 10).mean()) * 100)}


def main():
    q = C.leer("caudales_historicos.json")
    Q = pd.DataFrame(q["flow"], index=pd.date_range(q["from"], periods=len(q["flow"]["itaipu"])), dtype=float).interpolate(limit=3)
    out = {"nota": "Generado por scripts/impacto_afluentes.py", "rain": {}, "flow": {}}
    for rio in ("corrientes", "clorinda"):
        lev = C.H[rio].interpolate(limit=4, limit_area="inside")
        cambio = pd.DataFrame({j: lev.shift(-j) - lev.shift(5) for j in range(41)}) * 100
        tipico = cambio.groupby(cambio.index.month).median()
        ll = {}
        for i in C.L:
            s = C.L[i].rolling(5).sum()
            sel = eventos(s, .01)
            ll[i] = {"mm5": round(float(s[sel].median())), **medir(cambio, tipico, sel)}
        out["rain"][rio] = ll
        if rio == "corrientes":
            for k in ("itaipu", "paranaiba", "grande", "tiete", "paranapanema", "iguazu"):
                s = Q[k].diff(5)
                sel = eventos(s, .02)
                out["flow"][k] = {"up_m3s": round(float(s[sel].median()), -2), **medir(cambio, tipico, sel)}
    (C.D / "impacto_afluentes.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main()
