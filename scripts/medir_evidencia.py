#!/usr/bin/env python3
"""Mide las frases con acierto de "¿Por qué bajaría?" y escribe data/evidencia.json. Necesita numpy y pandas; no toca la red. Menos de un minuto.

1. La lluvia prevista a 7 días en el Alto Paraná (los cinco afluentes que llegan a Itaipú): cuando se previó poca, ¿llovió menos que lo normal? ¿Y pasó del doble de lo previsto?
   Pronósticos viejos de la NOAA y del modelo europeo (data/pronosticos_viejos.json) contra la NASA. Son pronósticos de verdad, hechos antes: no hay nada que ajustar.
2. Cuando los ríos de Brasil dicen que en 7 días Itaipú va a soltar bastante menos, ¿soltó menos? Sin mirar esa temporada ni las vecinas.
De cada una vale el número más bajo entre todos los casos, las temporadas parejas y los meses de crecida; en la de Itaipú, también esta crecida."""
import json

import numpy as np
import pandas as pd

import medir_alto_parana as A
from evidencia import ALTO_PARANA, ARCHIVO
from reglas import REGLAS

R, C = REGLAS["evidencia"], REGLAS["lluvia_comparada"]
D = ARCHIVO.parent
leer = lambda n: json.loads((D / n).read_text("utf-8"))  # noqa: E731


def parte(ok, t):
    """{días, temporadas, % de los días, % con cada temporada pesando igual}"""
    return {"days": len(ok), "seasons": len(set(t)), "pct": int(100 * ok.mean()), "pct_seasons": int(100 * np.mean([ok[t == z].mean() for z in sorted(set(t))]))}


def peor(xs):
    return min(v for x in xs for k, v in x.items() if k.startswith("pct"))


def lluvia():
    V, H = leer("pronosticos_viejos.json"), leer("lluvia_historica.json")
    area = {s["id"]: s["area_km2"] for r in leer("subcuencas.json")["rios"].values() for s in r}
    w = np.array([area[i] for i in ALTO_PARANA]) / sum(area[i] for i in ALTO_PARANA)
    cayo = (pd.DataFrame({i: pd.Series(H["rain"][i], pd.date_range(H["from"], periods=len(H["rain"][i])), dtype=float) for i in ALTO_PARANA}) * w).sum(axis=1, min_count=len(w))
    s = cayo.rolling(7).sum().shift(-7)
    base = s["1991":"2020"]
    normal = base.groupby(base.index.dayofyear).mean().rolling(31, center=True, min_periods=1).mean()
    z = [V["zonas"].index(i) for i in ALTO_PARANA]
    dijo = {n: pd.Series({pd.Timestamp(d): float(sum(p * (r[k][0] + r[k][1]) for p, k in zip(w, z))) for d, r in V[n].items()}) for n in ("noaa", "europeo")}
    dijo = {"noaa": dijo["noaa"], "promedio": ((dijo["noaa"] + dijo["europeo"]) / 2).dropna()}
    out = {}
    for que, si, bien in (("little", lambda f, c: f <= C["poca"] * c, lambda y, f, c: y < c), ("double", lambda f, c: f >= R["lluvia_minima_mm"], lambda y, f, c: y <= 2 * f), ("usual", lambda f, c: f >= 0, lambda y, f, c: y < c)):
        x = {}
        for n, f in dijo.items():
            y = s.reindex(f.index)
            c = np.array(normal.reindex(np.minimum(f.index.dayofyear, 365)))
            t, mes = np.asarray(f.index.year + (f.index.month >= 7)), np.asarray(f.index.month)
            q = y.notna().values & si(f, c).values if hasattr(si(f, c), "values") else y.notna().values & np.asarray(si(f, c))
            ok = np.asarray(bien(y, f, c)).astype(float)
            verano = q & ((mes >= 10) | (mes <= 3))
            x[n], x[n + "_oct_mar"] = parte(ok[q], t[q]), parte(ok[verano], t[verano])
        out[que] = {"of_10": peor(x.values()) // 10, "seasons": x["noaa"]["seasons"], **x}
    return {"from": min(V["noaa"]), "to": str(cayo.index[-1].date()), **out}


def itaipu():
    with np.errstate(all="ignore"):
        dias, X = A.datos()
        b = A.Banco(dias, X)
        dif = A.corr(X["itaipu"], -7) - X["itaipu"]
        _, p = b.ajustar(dif, A.ADELANTE, X["itaipu_in"] > 0, np.nan_to_num(np.where(X["itaipu"] > 15000, 4., 1.), nan=1), 3e-3)  # la misma cuenta que data/alto_parana.json, "ahead"
        q = (X["itaipu"] > R["itaipu_desde_m3s"]) & (p <= -R["itaipu_baja_pct"] / 100 * X["itaipu"]) & ~np.isnan(dif)
    esta = b.temp >= dias[-1].year + (dias[-1].month >= 7)
    ok = (dif < 0).astype(float)
    x = {"others": parte(ok[q & ~esta], b.temp[q & ~esta]), "this_flood": parte(ok[q & esta], b.temp[q & esta])}
    return {"of_10": peor(x.values()) // 10, "seasons": x["others"]["seasons"], "to": dias[-1].isoformat(), **x}


def main():
    sal = {"note": "Generado por scripts/medir_evidencia.py. little: se previó poca lluvia y llovió menos que lo normal. double: no llovió más del doble de lo previsto. usual: llovió menos que lo normal, sin mirar el pronóstico. "
                   "itaipu: los ríos de Brasil decían bastante menos en 7 días, y soltó menos. of_10: el porcentaje más bajo, sobre 10 y para abajo", "rain": lluvia(), "itaipu": itaipu()}
    ARCHIVO.write_text(json.dumps(sal, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(json.dumps(sal, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
