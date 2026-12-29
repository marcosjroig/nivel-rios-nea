#!/usr/bin/env python3
"""¿Cuánto acierta la cuenta? Prueba cada día de otros años y mide en qué parte de los casos la realidad cayó dentro de lo que se muestra.
Necesita numpy y pandas. Escribe data/certeza.json, de donde salen la sombra, los rangos de fechas y los "80 % seguro".
Con una carpeta como argumento, guarda ahí además cada pronóstico: predicho_<ciudad>.csv.

Cómo se prueba, para no hacer trampa:
  1. Se estima cada temporada sin mirar sus datos ni los de las vecinas, y con la lluvia futura DESCONOCIDA (la típica del mes).
  2. El margen con que se juzga cada temporada sale solo de las OTRAS temporadas.
  3. Cada temporada pesa igual, dure lo que dure: veinte días seguidos de una crecida no son veinte casos.
  4. Se mira por separado el río sobre evacuación, el río a menos de un metro y el resto.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

import calibrar_lluvia as C
import lluvia as W
from reglas import REGLAS

R = REGLAS["certeza"]
KS, DIAS, HASTA = REGLAS["dias_de_la_cuenta"], np.arange(1, 121), pd.Timestamp("2026-11-01")
SITUACIONES = ("sobre", "cerca", "resto")
MOSTRAR = (3, 7, 14, 30, 60)


def caminos(m, cuales, dias):
    """Altura estimada para los 120 días siguientes a cada día de 'dias' (filas), sin mirar su temporada ni las vecinas."""
    n, a = np.flatnonzero(dias), C.ANIO[dias]
    P = np.full((len(n), len(KS)), np.nan)
    for j, k in enumerate(KS):
        aj, V = C.Ajuste(m, cuales, k), C.cuentas(m, cuales, k, C.tipica).values[n]
        for t in np.unique(a):
            P[a == t, j] = C.estimar(V[a == t], cuales, aj.sin((t - 1, t, t + 1)))
    h = C.H[m["propio"]].values[n]
    return np.array([h[i] + np.interp(DIAS, [0, *KS], [0, *P[i]]) for i in range(len(n))])


def realidad(y, dias):
    v = np.r_[y.values, np.full(121, np.nan)]
    return np.array([v[i + 1:i + 121] for i in np.flatnonzero(dias)])


def cuantiles(e, t, ps):
    """Cuantiles donde cada temporada pesa igual. e: errores; t: temporada de cada uno."""
    q = np.isfinite(e)
    e, t = e[q], t[q]
    if not len(e):
        return [np.nan] * len(ps)
    _, inv, c = np.unique(t, return_inverse=True, return_counts=True)
    o = np.argsort(e)
    w = (1 / c)[inv][o]
    ac = (np.cumsum(w) - w / 2) / w.sum()
    return np.interp(ps, ac, e[o])


def por_temporada(x, t):
    """Promedio de cada temporada: {temporada: valor}."""
    q = np.isfinite(x)
    return pd.Series(x[q]).groupby(t[q]).mean()


def certeza(x, t):
    """x: 1 si la realidad cayó dentro, 0 si no. Devuelve % medido, casos, temporadas y entre qué valores puede estar por ser pocas temporadas."""
    s = por_temporada(x, t)
    if not len(s):
        return None
    az = np.random.default_rng(1).choice(s.values, (4000, len(s))).mean(1)
    return {"pct": round(100 * float(s.mean())), "days": int(np.isfinite(x).sum()), "seasons": len(s), "between": [round(100 * float(v)) for v in np.quantile(az, [.1, .9])]}


def primero(v, umbral, desde=0):
    """Primer día (1..120) en que cada camino está en 'umbral' o menos; 999 si no pasa."""
    d = np.where(np.isfinite(v), v, 99) <= np.reshape(umbral, (-1, 1))
    d &= DIAS >= np.reshape(desde, (-1, 1))
    return np.where(d.any(1), d.argmax(1) + 1, 999)


def margenes(E, t, bajo, alto):
    """Borde de abajo y de arriba del error para cada día, en metros. Se calcula en los días de la cuenta y se une con rectas."""
    q = np.array([cuantiles(E[:, k - 1], t, (bajo, alto)) for k in KS])
    q = np.maximum.accumulate(np.abs(np.c_[np.minimum(q[:, 0], 0), np.maximum(q[:, 1], 0)]))  # más lejos nunca se sabe más
    return -np.interp(DIAS, [0, *KS], [0, *q[:, 0]]), np.interp(DIAS, [0, *KS], [0, *q[:, 1]])


def picos(P, Y, h0):
    """(altura del punto más alto estimado, su día, altura del punto más alto real) en los 30 días siguientes."""
    p = P[:, :30].max(1)
    vale = np.isfinite(Y[:, :30]).sum(1) >= 25
    real = np.where(np.isfinite(Y[:, :30]), Y[:, :30], -99).max(1)
    return np.maximum(p, h0), np.where(p > h0, P[:, :30].argmax(1) + 1, 0), np.where(vale, np.maximum(real, h0), np.nan)


def probar(P, Y, h0, t, evac, ancho):
    """Certeza de una situación: el margen de cada temporada sale de las otras. ancho: qué parte de los errores entra en el margen."""
    lado = (1 - ancho) / 2
    E = Y - P
    lo, hi, extra = np.empty_like(P), np.empty_like(P), np.empty(len(P))
    pico, dpico, real_pico = picos(P, Y, h0)
    for a in np.unique(t):
        otros, yo = abs(t - a) > 1, t == a
        b, c = margenes(E[otros], t[otros], lado, 1 - lado)
        lo[yo], hi[yo] = P[yo] + b, P[yo] + c
        extra[yo] = max(0, cuantiles((real_pico - pico)[otros], t[otros], (R["punto_mas_alto"],))[0])
    en = np.where(np.isfinite(Y), (Y >= lo - .005) & (Y <= hi + .005), np.nan)
    out = {"levels": {str(k): certeza(en[:, k - 1], t) for k in MOSTRAR},
           "peak": certeza(np.where(np.isfinite(real_pico), real_pico <= pico + extra + .005, np.nan), t)}
    entero = np.isfinite(Y).sum(1) >= 110  # para saber cuándo pasó hace falta ver los cuatro meses
    for nombre, umbral, vale in (("minus_1m", pico - 1, entero), ("below_evac", np.full(len(P), evac), entero & (pico > evac))):
        a, m, z, r = (primero(v, umbral, dpico) for v in (lo, P, hi, Y))
        si = np.where(vale, (r >= a) & (r <= np.where(z == 999, 1000, z)), np.nan)
        err = por_temporada(np.where(vale, abs(np.minimum(r, 121) - np.minimum(m, 121)), np.nan), t)
        out[nombre] = {"closed": certeza(np.where(vale & (z != 999), si, np.nan), t), "open": certeza(np.where(vale & (z == 999) & (a != 999), si, np.nan), t),
                       "error_days": round(float(err.mean())) if len(err) else None}
    return out, en


def medir(ciudad, m, cuales, detalle=False, csv=None):
    y, evac = C.H[m["propio"]], m["evac_m"]
    V = C.matriz([c for c in cuales if not c.startswith("f:")]).notna().all(axis=1)
    dias = (V & (y > evac - REGLAS["probado_desde_m_bajo_evacuacion"]) & (y.index < HASTA)).values
    P, Y, h0, t = caminos(m, cuales, dias), realidad(y.where(y.index < HASTA), dias), y.values[dias], C.ANIO[dias]
    if csv:
        pd.concat([pd.DataFrame({"fecha": y.index[dias].date, "altura_hoy": h0.round(2), "plazo": k, "predicho_m": P[:, k - 1].round(3), "real_m": Y[:, k - 1].round(3)}) for k in KS]).to_csv(csv, index=False)
    out = {"evac_m": evac, "from": str(y.index[dias][0].date()), "situations": {}}
    clase = np.where(h0 >= evac, 0, np.where(h0 >= evac - 1, 1, 2))
    for j, s in enumerate(SITUACIONES):
        q = clase == j
        juntas = len(np.unique(t[q])) < R["temporadas_minimas"]
        if juntas:  # muy pocas temporadas: se juntan las dos situaciones de río alto
            q = clase <= 1
        E = Y[q] - P[q]
        for ancho in np.arange(R["objetivo"], .97, .02):  # se abre hasta que, sin mirar cada temporada, acierte lo que dice
            c, en = probar(P[q], Y[q], h0[q], t[q], evac, ancho)
            if np.mean([c["levels"][str(k)]["pct"] for k in (7, 14, 30)]) >= 100 * R["objetivo"] - 1:
                break
        lado = (1 - ancho) / 2
        b, a = margenes(E, t[q], lado, 1 - lado)
        pico, _, real = picos(P[q], Y[q], h0[q])
        err = {str(k): {"error": round(100 * float(por_temporada(abs(E[:, k - 1]), t[q]).mean())), "bias": -round(100 * float(por_temporada(E[:, k - 1], t[q]).mean()))} for k in MOSTRAR}
        out["situations"][s] = {"joined": juntas, "days": int(q.sum()), "seasons": len(np.unique(t[q])), "width": round(float(ancho), 2), "error_cm": err,
                                "margin_cm": {str(k): [round(100 * float(b[k - 1])), round(100 * float(a[k - 1]))] for k in KS},
                                "peak_extra_cm": max(0, round(100 * float(cuantiles(real - pico, t[q], (R["punto_mas_alto"],))[0]))), "certainty": c}
        if detalle and j == 0:
            sub = {}
            for n, z in (("1982/83", t[q] == 1983), ("1997/98", t[q] == 1998), ("2015/16", t[q] == 2016), ("El Niño", C.NINO.values[dias][q]), ("antes de 2001", t[q] < 2001)):
                if z.any():
                    sub[n] = {str(k): (certeza(en[z][:, k - 1], t[q][z]) or {}).get("pct") for k in MOSTRAR} | {"dias": int(z.sum())}
            print("   dentro del margen, solo en:", sub)
    return out


def lago():
    """Posadas: la altura de hoy se mantiene, con el margen que se muestra. Se mide desde 2012, con el lago ya en su cota."""
    f = next(c["fall"] for c in C.leer("calibracion.json")["cities"] if c["id"] == "posadas")
    y = C.H["posadas"].loc["2012":HASTA]
    t = C.ANIO[C.H.index.get_indexer(y.index)]
    ban = lambda d: f["band_7"] * (d / 7) ** .5 if d <= 7 else f["band_7"] + (f["band_30"] - f["band_7"]) * (d - 7) / 23  # noqa: E731
    return {"levels": {str(k): certeza(np.where((y.shift(-k) - y).notna(), abs(y.shift(-k) - y) <= ban(k) + .005, np.nan), t) for k in (3, 7, 14, 30)},
            "from": "2012-01-01", "days": int(y.notna().sum()), "seasons": len(np.unique(t))}


def main():
    carpeta = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    sal = {"nota": "Generado por scripts/medir_certeza.py. pct: en qué parte de los casos pasados la realidad cayó dentro de lo que se muestra, medido sin mirar esa temporada.", "rivers": {}}
    f = lambda z: z and f"{z['pct']}% ({z['between'][0]}-{z['between'][1]}; {z['seasons']} t)"  # noqa: E731
    for ciudad, m in C.MODELO.items():
        sal["rivers"][ciudad] = {}
        for n, cuales in (("principal", W.nombres(m)), ("respaldo", W.nombres(m, True))):
            x = sal["rivers"][ciudad][n] = medir(ciudad, m, cuales, n == "principal", carpeta and n == "principal" and carpeta / f"predicho_{ciudad}.csv")
            for s, v in x["situations"].items():
                c = v["certainty"]
                print(f"{ciudad} {n} {s}: {v['days']} días, {v['seasons']} temporadas, ancho {v['width']}\n   error y sesgo", {k: (e["error"], e["bias"]) for k, e in v["error_cm"].items()},
                      "margen", {k: v["margin_cm"].get(str(k)) for k in MOSTRAR}, "\n   alturas", {k: f(z) for k, z in c["levels"].items()}, "\n   pico +", v["peak_extra_cm"], f(c["peak"]),
                      *(f"| {k} cerrado {f(c[k]['closed'])} abierto {f(c[k]['open'])} error {c[k]['error_days']} d" for k in ("minus_1m", "below_evac")), flush=True)
    sal["rivers"]["posadas"] = lago()
    print("posadas", {k: v["pct"] for k, v in sal["rivers"]["posadas"]["levels"].items()})
    (C.D / "certeza.json").write_text(json.dumps(sal, ensure_ascii=False, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    main()
