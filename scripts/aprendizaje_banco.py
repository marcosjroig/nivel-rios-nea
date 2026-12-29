#!/usr/bin/env python3
"""Banco de prueba de las cuentas que aprenden solas. Compara varias contra "queda igual" y contra la cuenta de la página.

Reglas, las mismas para todas:
  1. Cada temporada (julio a junio) se estima sin mirar sus datos ni los de las dos vecinas.
  2. Lo que cada cuenta tenga para elegir (cuánto frenar, cuántos árboles, desde qué altura aprender) lo elige ahí adentro, sin ver la temporada que se prueba.
  3. La lluvia futura es la típica del mes, o la que NOAA PREVEÍA ese día (--prevista). Nunca la que cayó.
  4. Cada temporada pesa igual. La diferencia se vuelve a sortear por temporadas para saber si es real o casualidad.
La crecida de nov-dic de 2026 va aparte y no entra en ningún ajuste.

Uso: aprendizaje_banco.py [--prevista] [--plazos=7,16,30] [cuenta,cuenta...]   Necesita numpy, pandas, scikit-learn y lightgbm.
Agrega sus resultados a data/aprendizaje_banco.json. Entre 1 y 20 minutos por cuenta.
"""
import json
import os
import sys

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from joblib import Parallel, delayed  # noqa: E402

import calibrar_lluvia as C  # noqa: E402
import lluvia as W  # noqa: E402

PLAZOS, FIN, T = (3, 7, 10, 14, 16, 21, 30), pd.Timestamp("2026-11-01"), C.ANIO
FUERTES = {"1982/83": 1983, "1997/98": 1998, "2015/16": 2016}
CORTES = (3, 2, 1.5, 1)  # desde cuántos metros por debajo de evacuación se aprende


def escala(X):
    m, s = X.mean(0), X.std(0) + 1e-9
    return lambda V: np.clip((V - m) / s, -C.TOPE, C.TOPE)


def ridge(X, y, w, fuerza=C.FUERZA, libre=None):
    m, s = X.mean(0), X.std(0) + 1e-9
    Z = (X - m) / s
    zm, ym = np.average(Z, axis=0, weights=w), np.average(y, weights=w)
    b = np.linalg.solve(((Z - zm) * w[:, None]).T @ (Z - zm) + fuerza * np.eye(Z.shape[1]), ((Z - zm) * w[:, None]).T @ (y - ym))

    def estimar(V):
        z = (V - m) / s
        return ym + (np.where(libre, z, np.clip(z, -C.TOPE, C.TOPE)) - zm) @ b
    return estimar


# Cada cuenta: (opciones, función). La función recibe (opción, X, y, peso, temporada, metros sobre evacuación, cuáles van sin tope)
def actual(o, X, y, w, t, h, li):
    return ridge(X, y, w, o, li)


def rio_alto(o, X, y, w, t, h, li):
    q = h > -o
    return ridge(X[q], y[q], w[q], C.FUERZA, li)


def elastica(o, X, y, w, t, h, li):
    from sklearn.linear_model import ElasticNet
    e, q = escala(X), slice(None, None, 3)
    m = ElasticNet(alpha=o, l1_ratio=.5).fit(e(X[q]), y[q], sample_weight=w[q])
    return lambda V: m.predict(e(V))


def arboles(o, X, y, w, t, h, li):
    import lightgbm as lgb
    q = slice(None, None, 3)
    return lgb.LGBMRegressor(num_leaves=o[0], n_estimators=o[1], learning_rate=.04, min_child_samples=40, subsample=.7, subsample_freq=1, colsample_bytree=.4,
                             reg_lambda=20, verbose=-1, n_jobs=1, random_state=1).fit(X[q], y[q], sample_weight=w[q]).predict


def hibrida(o, X, y, w, t, h, li):
    """La cuenta actual, más árboles que aprenden el error que ella comete en temporadas que no vio."""
    p = np.empty(len(y))
    for g in np.array_split(np.unique(t), 5):
        q = np.isin(t, g)
        p[q] = ridge(X[~q], y[~q], w[~q], C.FUERZA, li)(X[q])
    r, a = ridge(X, y, w, C.FUERZA, li), arboles(o, np.c_[X, p], y - p, w, t, h, li)
    return lambda V: (lambda z: z + a(np.c_[V, z]))(r(V))


def gauss(o, X, y, w, t, h, li):
    """Proceso gaussiano: una recta más una corrección suave según los días parecidos."""
    from sklearn.gaussian_process import GaussianProcessRegressor as GP
    from sklearn.gaussian_process.kernels import RBF, ConstantKernel, DotProduct, WhiteKernel
    a, b = np.flatnonzero(w > 1), np.flatnonzero(w <= 1)
    q, e, s, r = np.r_[a[::max(1, len(a) // 500)], b[::max(1, len(b) // 250)]], escala(X), y.std(), np.sqrt(X.shape[1])
    m = GP(DotProduct(1) + ConstantKernel(o[0]) * RBF(o[1]) + WhiteKernel(.1), optimizer=None).fit(e(X[q]) / r, y[q] / s)
    return lambda V: m.predict(e(V) / r) * s


def red(o, X, y, w, t, h, li):
    """Red neuronal chica: promedio de tres."""
    from sklearn.neural_network import MLPRegressor
    e, s, q = escala(X), y.std(), np.r_[np.arange(0, len(y), 3), np.flatnonzero(w > 1)[::2]]
    ms = [MLPRegressor(hidden_layer_sizes=(8,), alpha=o, max_iter=30, random_state=i, learning_rate_init=.003).fit(e(X[q]), y[q] / s) for i in range(3)]
    return lambda V: np.mean([m.predict(e(V)) for m in ms], axis=0) * s


CUENTAS = {"actual": ((C.FUERZA,), actual), "ridge": ((100, 300, 1000, 3000, 10000), actual), "elastica": ((.003, .01, .03), elastica), "rio_alto": (CORTES, rio_alto),
           "arboles": (((4, 150), (8, 300)), arboles), "hibrida": (((4, 60), (4, 150)), hibrida), "gauss": (((.1, 1), (1, 1)), gauss), "red": ((10, 100), red)}


def prevista():
    """(grupo, k) -> lluvia que se preveía para los k días siguientes; después del día 15, la típica."""
    runs = {pd.Timestamp(d): r for d, r in C.leer("aprendizaje_prevista.json")["runs"].items()}

    def f(g, k):
        n, s = min(k, 15), pd.Series(np.nan, index=C.H.index)
        for d, r in runs.items():
            if d in s.index:
                s[d] = sum(r[g][:n])
        return s + C.tipica(g, k) - C.tipica(g, n)
    return f


def probar(ciudad, k, nombre, futura):
    """Cambio estimado (m) en cada día con el río a menos de 1 m de evacuación o más. NaN si no se puede."""
    m, (opciones, hacer) = C.MODELO[ciudad], CUENTAS[nombre]
    y, cuales = C.H[m["propio"]], W.nombres(m)
    X, E, d = C.cuentas(m, cuales, k).values, C.cuentas(m, cuales, k, futura).values, (y.shift(-k) - y).values
    sin = [i for i, c in enumerate(cuales) if c != "cst"]
    X, E, h = X[:, sin], E[:, sin], y.values - m["evac_m"]
    li, w = np.array([W.sin_tope(cuales[i]) for i in sin]), np.where(h > -1, 4., 1.)
    sirve = np.isfinite(X).all(1) & np.isfinite(d) & (h > -3) & (y.index < FIN - pd.Timedelta(days=k))
    pedir, P = np.isfinite(E).all(1) & (h >= -1), np.full(len(y), np.nan)
    ajustar = lambda q, o: hacer(o, X[q], d[q], w[q], T[q], h[q], li)  # noqa: E731
    for a in np.unique(T[pedir]):
        q, o = sirve & (abs(T - a) > 1), opciones[0]
        if len(opciones) > 1:
            err = {x: [] for x in opciones}
            for g in np.array_split(np.unique(T[q]), 5):  # se elige con las temporadas de entrenamiento solamente
                z = q & np.isin(T, g) & (h >= -1)
                for x in opciones if z.any() else ():
                    err[x] += list(pd.Series(abs(ajustar(q & ~np.isin(T, g), x)(X[z]) - d[z])).groupby(T[z]).mean())
            o = min(err, key=lambda x: np.mean(err[x]))
        z = pedir & (T == a)
        P[z] = ajustar(q, o)(E[z])
    return P


def temporadas(P, ciudad, k, desde):
    """Error medio (cm) de cada temporada."""
    m = C.MODELO[ciudad]
    y = C.H[m["propio"]]
    e = abs(P - (C.A[m["propio"]].shift(-k) - y).values) * 100
    q = np.isfinite(e) & (y.values >= m["evac_m"] - desde)
    q26 = q & (y.index >= FIN)
    s = pd.Series(e[q & (y.index < FIN)]).groupby(T[q & (y.index < FIN)]).mean()
    return s, (round(float(e[q26].mean())) if q26.any() else None), int((q & (y.index < FIN)).sum())


def comparar(s, base):
    d = (s - base).dropna().values
    z = np.random.default_rng(1).choice(d, (4000, len(d))).mean(1)
    return [round(float(x), 1) for x in (d.mean(), *np.quantile(z, [.05, .95]))]


def main():
    con = "--prevista" in sys.argv
    pedidas = [x for a in sys.argv[1:] if a[0] != "-" for x in a.split(",")] or list(CUENTAS)
    plazos = next(([int(k) for k in a[9:].split(",")] for a in sys.argv if a.startswith("--plazos=")), PLAZOS)
    futura, archivo = prevista() if con else C.tipica, C.D / "aprendizaje_banco.json"
    todo = json.loads(archivo.read_text("utf-8")) if archivo.exists() else {"nota": "Generado por scripts/aprendizaje_banco.py. Error medio en cm; cada temporada pesa igual. dif: contra la cuenta actual, y entre qué valores está con 90 % de seguridad"}
    sal = todo.setdefault("con_lluvia_prevista" if con else "sin_saber_la_lluvia", {})
    lista = [(c, k, n) for c in ("corrientes", "clorinda") for n in dict.fromkeys(["actual", *pedidas]) for k in plazos]
    R = dict(zip(lista, Parallel(3, batch_size=1)(delayed(probar)(c, k, n, futura) for c, k, n in lista)))
    for (c, k, n), P in list(R.items()):
        if n == "actual":
            R[c, k, "queda_igual"] = np.where(np.isfinite(P), 0., np.nan)
    for (c, k, n), P in R.items():
        x = sal.setdefault(c, {}).setdefault(n, {}).setdefault(str(k), {})
        for zona, desde in (("alto", 1), ("sobre_evacuacion", 0)):
            (s, hoy, dias), base = temporadas(P, c, k, desde), temporadas(R[c, k, "actual"], c, k, desde)[0]
            x[zona] = {"cm": round(float(s.mean()), 1), "temporadas": len(s), "dias": dias, "dif": comparar(s, base), "nov_dic_2026": hoy, **{a: round(float(s[b])) for a, b in FUERTES.items() if b in s}}
            if zona == "alto" and n != "actual":
                x["gana_en"] = round(100 * float((s < base).mean()))
    archivo.write_text(json.dumps(todo, ensure_ascii=False) + "\n", "utf-8")
    for c in sal:
        for n in dict.fromkeys(["queda_igual", "actual", *pedidas]):
            print(c, n, *(f"| {k}d {v['alto']['cm']} {v['alto']['dif']} sobre {v['sobre_evacuacion']['cm']} 2026 {v['alto']['nov_dic_2026']}" for k, v in sal[c].get(n, {}).items()), flush=True)


if __name__ == "__main__":
    main()
