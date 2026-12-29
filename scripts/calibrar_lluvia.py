#!/usr/bin/env python3
"""Calibra y prueba el modelo de lluvia con 1981-2026. Necesita numpy y pandas. Escribe data/modelo_lluvia.json.

Prueba: cada crecida se estima sin usar los datos de su propio año ni de los vecinos, y con la lluvia futura DESCONOCIDA.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import bajada as B
from lluvia import GRUPOS, VENTANAS

D = Path(__file__).resolve().parent.parent / "data"
leer = lambda n: json.loads((D / n).read_text("utf-8"))  # noqa: E731
KS = [3, 7, 14, 21, 30, 45, 60, 90, 120]
RIOS = {"clorinda": (6.0, ["paraguay_medio", "pantanal", "andes"], 2.98), "corrientes": (7.0, ["paraguay_medio", "parana_medio", "parana_alto"], 3.29)}

ll, al, sub = leer("lluvia_historica.json"), leer("alturas_historicas.json"), leer("subcuencas.json")["rios"]
areas = {s["id"]: s["area_km2"] for r in sub.values() for s in r}
L = pd.DataFrame(ll["rain"], index=pd.date_range(ll["from"], periods=len(ll["rain"]["iguazu"])), dtype=float)
H = pd.DataFrame(al["levels"], index=pd.date_range(al["from"], periods=len(al["levels"]["corrientes"])), dtype=float)
G = {g: (L[i] * [areas[x] for x in i]).sum(axis=1) / sum(areas[x] for x in i) for g, i in GRUPOS.items()}
MES = dict(zip("DJF JFM FMA MAM AMJ MJJ JJA JAS ASO SON OND NDJ".split(), range(1, 13)))
ONI = pd.Series({pd.Timestamp(y, MES[t], 15): a for t, y, a in leer("oni.json")["oni"]}).sort_index().resample("D").interpolate().reindex(H.index).ffill()
TOPE_ONI = 2.6
NINO = ONI >= 0.8
CLIMA = {g: G[g][NINO.reindex(G[g].index).fillna(False)].groupby(lambda d: d.month).mean() for g in G}
ANIO = pd.Series(H.index.year + (H.index.month >= 7), index=H.index)


OTRO = {"corrientes": "clorinda"}  # la altura del Paraguay ayuda a estimar Corrientes: el error baja cerca de un 20 %


def matriz(lev, grupos, rio=None):
    F = {"d1": lev.diff(), "d3": lev.shift(1) - lev.shift(3), "d7": lev.shift(3) - lev.shift(7), "d14": lev.shift(7) - lev.shift(14), "lev": lev - lev.median()}
    for g in grupos:
        c = G[g].reindex(lev.index).cumsum()
        for a, b in VENTANAS:
            F[f"{g}_{a}_{b}"] = c.shift(a) - c.shift(b)
    if OTRO.get(rio):
        o = H[OTRO[rio]].interpolate(limit=4, limit_area="inside")
        F["py"], F["py7"] = o - o.median(), o - o.shift(7)
    F["oni"], F["cst"] = ONI.clip(upper=TOPE_ONI), 1.0
    return pd.DataFrame(F, index=lev.index)


def matriz_afluentes(lev, F):
    """La lluvia de cada uno de los 14 afluentes en lugar de la de los 5 grupos."""
    X = F[[c for c in F if not any(c.startswith(g + "_") for g in GRUPOS)]].copy()
    for i in L:
        c = L[i].reindex(lev.index).cumsum()
        for a, b in VENTANAS[:5]:
            X[f"{i}_{a}_{b}"] = c.shift(a) - c.shift(b)
    return X


def matriz_caudales(lev, F):
    """Suma el caudal de Itaipú y del Iguazú (ONS, desde 2000), con el día de atraso con que llega el dato."""
    h, X, med = leer("caudales_historicos.json"), F.copy(), {}
    for k in ("itaipu", "iguazu"):
        s = pd.Series(h["flow"][k], index=pd.date_range(h["from"], periods=len(h["flow"][k])), dtype=float).interpolate(limit=3) / 1000
        med[k] = round(float(s.median()), 3)
        s = s.shift(1, freq="D").reindex(lev.index)
        X[f"q_{k}_n"], X[f"q_{k}_d2"], X[f"q_{k}_d7"] = s - med[k], s - s.shift(2), s.shift(2) - s.shift(7)
    return X, med


def para_json(v):
    cols, m, sd, b = v
    return {"coef": [round(float(x), 5) for x in b], "mean": [round(float(x), 4) for x in m], "sd": [round(float(x), 4) for x in sd]}


def ajustar(lev, F, k, evac, grupos, usar):
    X = F.copy()
    for g in grupos:
        c = G[g].reindex(lev.index).cumsum()
        X["fut_" + g] = c.shift(-k) - c
    y = lev.shift(-k) - lev
    ok = X.notna().all(axis=1) & y.notna() & (lev > evac - 3) & usar
    V, j = X[ok].values, list(X).index("cst")
    m, sd = V.mean(0), V.std(0) + 1e-9
    m[j], sd[j] = 0, 1
    Z, w = (V - m) / sd, np.where(lev[ok] > evac - 1, 4, 1)  # las crecidas pesan más
    P = 300 * np.eye(Z.shape[1])
    P[j, j] = 0
    return list(X), m, sd, np.linalg.solve((Z * w[:, None]).T @ Z + P, (Z * w[:, None]).T @ y[ok].values)


def camino(h0, fila, modelos, t, factor=1.0, tope=None):
    pts = [(0, h0)]
    for k, (cols, m, sd, b) in modelos.items():
        dias = pd.date_range(t + pd.Timedelta(days=1), periods=k)
        v = np.array([fila[c] if not c.startswith("fut_") else factor * sum(CLIMA[c[4:]][d.month] for d in dias) for c in cols])
        z = (v - m) / sd
        pts.append((k, h0 + (z if tope is None else np.clip(z, -tope, tope)) @ b))
    return np.interp(np.arange(121), *zip(*pts))


def peso_lluvia(rio, exceso):
    """Solo para la tabla de crecidas de abajo; la página usa REGLAS.md. Cuánto pesa la lluvia contra la historia. En crecidas grandes del Paraguay manda la lluvia."""
    return 0.5 if rio == "corrientes" else float(np.clip((exceso - 0.9) / 0.6, 0, 1))


def main():
    salida = {"nota": "Generado por scripts/calibrar_lluvia.py", "oni_max": TOPE_ONI, "rivers": {}, "climate_nino_mm_day": {g: [round(float(CLIMA[g].get(i, G[g].mean())), 2) for i in range(1, 13)] for g in G}}
    fac = {}
    for g in G:  # cuánto varía la lluvia de 45 días en años de El Niño contra su promedio
        s = G[g].rolling(45).sum()
        esp = pd.Series([CLIMA[g][d.month] for d in s.index], index=s.index).rolling(45).sum()
        r = (s / esp)[NINO.reindex(s.index).fillna(False)].dropna()
        fac[g] = [round(float(r.quantile(q)), 2) for q in (.2, .8)]
    salida["scenario_factors"] = {"seco": round(np.mean([f[0] for f in fac.values()]), 2), "lluvioso": round(np.mean([f[1] for f in fac.values()]), 2)}
    print("factores de lluvia (6 de cada 10 períodos de El Niño):", salida["scenario_factors"])
    ev = leer("crecidas.json")["rivers"]
    for rio, (evac, grupos, habitual) in RIOS.items():
        lev = H[rio].interpolate(limit=4, limit_area="inside")
        F, err, cache = matriz(lev, grupos, rio), [], {}
        for e in ev[rio]["events"]:
            t = pd.Timestamp(e["peak_date"])
            if t < pd.Timestamp("1982-01-01") or e["peak_m"] < evac + 0.3 or F.loc[t].isna().any():
                continue
            a = ANIO[t]
            if a not in cache:
                cache[a] = {k: ajustar(lev, F, k, evac, grupos, (ANIO < a - 1) | (ANIO > a + 1)) for k in KS}
            obj = round((evac - e["peak_m"]) * 100)
            otras = B.con_peso(B.parecidas([x for x in ev[rio]["events"] if x is not e], e["peak_m"]), e["nino"])
            cur = [B.escalar(x, e["peak_m"], habitual) for x in otras]
            hist = np.array([B.cuantil([c[d] for c in cur if c[d] is not None], .5) for d in range(121)])
            llu = (camino(lev[t], F.loc[t], cache[a], t) - lev[t]) * 100
            w = peso_lluvia(rio, e["peak_m"] - evac)
            dias = lambda c: next((i for i, x in enumerate(c) if x <= obj), 121)  # noqa: E731
            err.append((min(121, B.dias_hasta(e["cm"], obj)), dias(hist), dias(llu), dias(w * llu + (1 - w) * hist), e["peak_m"] - evac, e["nino"]))
        r = np.array(err, float)
        res = {}
        for nombre, q in (("todas", r[:, 0] > -1), ("grandes", r[:, 4] >= 1.3)):
            res[nombre] = {"n": int(q.sum()), **{k: round(float(abs(r[q, i] - r[q, 0]).mean()), 1) for k, i in (("historia", 1), ("lluvia", 2), ("combinado", 3))}}
        print(rio, res)
        final = {k: ajustar(lev, F, k, evac, grupos, pd.Series(True, index=H.index)) for k in KS}
        salida["rivers"][rio] = {"evac_m": evac, "other": OTRO.get(rio), "other_median_m": round(float(H[OTRO[rio]].median()), 2) if OTRO.get(rio) else None, "groups": grupos, "median_m": round(float(lev.median()), 2), "features": final[3][0], "backtest_mean_error_days": res,
                                 "horizons": {str(k): {"coef": [round(float(x), 5) for x in v[3]], "mean": [round(float(x), 4) for x in v[1]], "sd": [round(float(x), 4) for x in v[2]]} for k, v in final.items()}}
        if rio == "corrientes":
            FA, (FQ, med) = matriz_afluentes(lev, F), matriz_caudales(lev, F)
            todo, ms = pd.Series(True, index=H.index), {}
            for nombre, X in (("afluentes", FA), ("caudales", FQ)):
                a = {k: ajustar(lev, X, k, evac, grupos, todo) for k in KS}
                ms[nombre] = {"features": a[3][0], "horizons": {str(k): para_json(v) for k, v in a.items()}}
            ms["caudales"]["flow_median"] = med
            salida["rivers"][rio]["models"] = ms
    (D / "modelo_lluvia.json").write_text(json.dumps(salida, ensure_ascii=False), "utf-8")


if __name__ == "__main__":
    main()
