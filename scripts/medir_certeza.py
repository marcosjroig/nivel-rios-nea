#!/usr/bin/env python3
"""¿Cuánto acierta la cuenta? Prueba cada día de otros años y mide en qué parte de los casos la realidad cayó dentro de lo que se muestra.
Necesita numpy y pandas. Escribe data/certeza.json, de donde salen la sombra, los rangos de fechas y los "80 % seguro".
Con una carpeta como argumento, guarda ahí además cada pronóstico: predicho_<ciudad>.csv.

Cómo se prueba, para no hacer trampa:
  1. Se estima cada temporada sin mirar sus datos ni los de las vecinas, y con la lluvia futura DESCONOCIDA (la típica del mes).
  2. El margen con que se juzga cada temporada sale solo de las OTRAS temporadas.
  3. Cada temporada pesa igual, dure lo que dure: veinte días seguidos de una crecida no son veinte casos.
  4. Se mira por separado el río sobre evacuación, el río a menos de un metro y el resto. En el Paraná, además, los días con el Paraguay alto.
  5. La crecida de este año también cuenta, como una temporada más, con los días que ya se saben.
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
KS, DIAS, ESTA = REGLAS["dias_de_la_cuenta"], np.arange(1, 121), int(C.ANIO[-1])  # ESTA: la temporada en curso
SITUACIONES = ("sobre", "cerca", "resto")
VER = (3, 7, 14, 30)


def caminos(m, cuales, dias):
    """Altura estimada para los 120 días siguientes a cada día de 'dias' (filas), sin mirar su temporada ni las vecinas."""
    n, a = np.flatnonzero(dias), C.ANIO[dias]
    P = np.full((len(n), len(KS)), np.nan)
    for j, k in enumerate(KS):
        aj, V = C.Ajuste(m, cuales, k), C.cuentas(m, cuales, k, C.tipica).values[n]
        for t in np.unique(a):
            P[a == t, j] = C.estimar(V[a == t], cuales, aj.sin((t - 1, t, t + 1)))
    P = np.array([v for _, v in W.suavizar(list(zip(KS, P.T)), REGLAS["suavizar_dias"])]).T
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


def de_esta_crecida(E, dia, hoy):
    """Margen (abajo, arriba) por plazo con los errores de la misma crecida que ya se podían comprobar el día 'hoy'. E y dia: errores y fechas de esa crecida."""
    b, a = [0.0], [0.0]
    for k in KS:
        e = E[dia + k <= hoy, k - 1]
        e = e[np.isfinite(e)]
        x = np.quantile(e, (.1, .9)) if len(e) >= R["dias_minimos_esta_crecida"] and k <= R["esta_crecida_hasta_dia"] else (0, 0)
        b.append(min(b[-1], float(x[0])))
        a.append(max(a[-1], float(x[1])))
    return b, a


def picos(P, Y, h0):
    """(altura del punto más alto estimado, su día, altura del punto más alto real) en los 30 días siguientes."""
    p = P[:, :30].max(1)
    vale = np.isfinite(Y[:, :30]).sum(1) >= 25
    real = np.where(np.isfinite(Y[:, :30]), Y[:, :30], -99).max(1)
    return np.maximum(p, h0), np.where(p > h0, P[:, :30].argmax(1) + 1, 0), np.where(vale, np.maximum(real, h0), np.nan)


def probar(P, Y, h0, t, dia, evac, ancho, casos_aparte):
    """Certeza de una situación: el margen de cada temporada sale de las otras. ancho: qué parte de los errores entra en el margen.
    Devuelve la certeza de todos los días, la de cada caso aparte y, para cada día y plazo, si cayó dentro."""
    lado = (1 - ancho) / 2
    E = Y - P
    lo, hi, extra = np.empty_like(P), np.empty_like(P), np.empty(len(P))
    pico, dpico, real_pico = picos(P, Y, h0)
    for a in np.unique(t):
        otros, yo = abs(t - a) > 1, t == a
        b, c = margenes(E[otros], t[otros], lado, 1 - lado)
        lo[yo], hi[yo] = P[yo] + b, P[yo] + c
        if yo.sum() > R["dias_minimos_esta_crecida"]:  # y nunca más angosto que lo que ya erró en la misma crecida, como en la página
            for n in np.flatnonzero(yo):
                x, z = (np.interp(DIAS, [0, *KS], v) for v in de_esta_crecida(E[yo], dia[yo], dia[n]))
                lo[n], hi[n] = np.minimum(lo[n], P[n] + x), np.maximum(hi[n], P[n] + z)
        extra[yo] = max(0, cuantiles((real_pico - pico)[otros], t[otros], (R["punto_mas_alto"],))[0])
    en = np.where(np.isfinite(Y), (Y >= lo - .005) & (Y <= hi + .005), np.nan)
    pasa = np.where(np.isfinite(real_pico), real_pico <= pico + extra + .005, np.nan)
    casos = {}
    entero = np.isfinite(Y).sum(1) >= 110  # para saber cuándo pasó hace falta ver los cuatro meses
    for nombre, umbral, vale in (("minus_1m", pico - 1, entero), ("below_evac", np.full(len(P), evac), entero & (pico > evac))):
        a, m, z, r = (primero(v, umbral, dpico) for v in (lo, P, hi, Y))
        # between: cayó entre las dos fechas. not_before: no fue antes de la primera. by_mid: ya había bajado para la fecha del medio
        casos[nombre] = {"between": np.where(vale & (z != 999), (r >= a) & (r <= z), np.nan), "not_before": np.where(vale & (a != 999), r >= a, np.nan),
                         "by_mid": np.where(vale & (m != 999), r <= m, np.nan), "error": np.where(vale, abs(np.minimum(r, 121) - np.minimum(m, 121)), np.nan)}

    def resumir(q):
        o = {"levels": {str(k): certeza(en[q][:, k - 1], t[q]) for k in KS}, "peak": certeza(pasa[q], t[q])}
        for n, c in casos.items():
            e = por_temporada(c["error"][q], t[q])
            o[n] = {k: certeza(c[k][q], t[q]) for k in ("between", "not_before", "by_mid")} | {"error_days": round(float(e.mean())) if len(e) else None}
        return o
    return resumir(np.ones(len(P), bool)), {n: resumir(q) for n, q in casos_aparte.items() if q.any()}, en


def medir(ciudad, m, cuales, csv=None):
    y, evac = C.H[m["propio"]], m["evac_m"]
    V = C.matriz([c for c in cuales if not c.startswith("f:")]).notna().all(axis=1)
    dias = (V & (y > evac - REGLAS["probado_desde_m_bajo_evacuacion"])).values
    P, Y, h0, t = caminos(m, cuales, dias), realidad(y, dias), y.values[dias], C.ANIO[dias]
    n = np.flatnonzero(dias)
    paraguay = C.H["clorinda"].values[dias] >= C.MODELO["clorinda"]["evac_m"] if m.get("frenado") else np.zeros(len(P), bool)
    if csv:
        pd.concat([pd.DataFrame({"fecha": y.index[dias].date, "altura_hoy": h0.round(2), "plazo": k, "predicho_m": P[:, k - 1].round(3), "real_m": Y[:, k - 1].round(3)}) for k in KS]).to_csv(csv, index=False)
    out = {"evac_m": evac, "from": str(y.index[dias][0].date()), "highest_m": round(float(h0[t < ESTA].max()), 2), "situations": {}}
    clase = np.where(h0 >= evac, 0, np.where(h0 >= evac - 1, 1, 2))
    for j, s in enumerate(SITUACIONES):
        q = clase == j
        juntas = len(np.unique(t[q & (t < ESTA)])) < R["temporadas_minimas"]
        if juntas:  # muy pocas temporadas: se juntan las dos situaciones de río alto
            q = clase <= 1
        E = Y[q] - P[q]
        for ancho in np.arange(R["objetivo"], .97, .02):  # se abre hasta que, sin mirar cada temporada, acierte lo que dice
            c, aparte, en = probar(P[q], Y[q], h0[q], t[q], n[q], evac, ancho, {"high_paraguay": paraguay[q], "this_flood": t[q] == ESTA})
            if np.mean([c["levels"][str(k)]["pct"] for k in (7, 14, 30)]) >= 100 * R["objetivo"] - 1:
                break
        lado = (1 - ancho) / 2
        b, a = margenes(E, t[q], lado, 1 - lado)
        pico, _, real = picos(P[q], Y[q], h0[q])
        medio = lambda x, z: None if not (z & np.isfinite(x)).any() else round(100 * float(por_temporada(x[z], t[q][z]).mean()))  # noqa: E731
        todo = np.ones(q.sum(), bool)
        como = lambda z: {str(k): {"error": medio(abs(E[:, k - 1]), z), "bias": medio(-E[:, k - 1], z), "pct": (certeza(en[z][:, k - 1], t[q][z]) or {}).get("pct"), "days": int(np.isfinite(E[z][:, k - 1]).sum())} for k in KS}  # noqa: E731
        out["situations"][s] = {"joined": juntas, "days": int(q.sum()), "seasons": len(np.unique(t[q])), "width": round(float(ancho), 2),
                                "error_cm": {k: {n: v[n] for n in ("error", "bias")} for k, v in como(todo).items()},
                                "margin_cm": {str(k): [round(100 * float(b[k - 1])), round(100 * float(a[k - 1]))] for k in KS},
                                "peak_extra_cm": max(0, round(100 * float(cuantiles(real - pico, t[q], (R["punto_mas_alto"],))[0]))),
                                "certainty": c, "apart": aparte,
                                "years": {n: {k: v for k, v in como(z).items() if int(k) <= 30} for n, z in (("1982/83", t[q] == 1983), ("1997/98", t[q] == 1998), ("2015/16", t[q] == 2016), ("ahora", t[q] == ESTA), ("antes de 2001", t[q] < 2001)) if z.any()} if j == 0 else None}
    q = (t == ESTA) & (clase <= 1)
    if q.any():  # esta crecida: el margen que se muestra nunca es más angosto que lo que la cuenta erró en ella
        E = (Y - P)[q]
        b, a = de_esta_crecida(E, n[q], len(y))
        out["this_flood"] = {"season": ESTA, "from": str(y.index[dias][q][0].date()), "to": str(y.index[-1].date()), "margin_cm": {str(k): [round(100 * b[j + 1]), round(100 * a[j + 1])] for j, k in enumerate(KS)},
                             "tests": {str(k): {"days": int(np.isfinite(E[:, k - 1]).sum()), "error": round(100 * float(np.nanmean(abs(E[:, k - 1])))), "bias": -round(100 * float(np.nanmean(E[:, k - 1])))} for k in VER if np.isfinite(E[:, k - 1]).sum() >= R["dias_minimos_esta_crecida"]}}
    return out


def lago():
    """Posadas: la altura de hoy se mantiene, con el margen de lo que cambió el lago otras veces. Se mide desde 2012, con el lago ya en su cota."""
    y = C.H["posadas"].loc["2012":]
    t = C.ANIO[C.H.index.get_indexer(y.index)]
    out = {"from": "2012-01-01", "days": int(y.notna().sum()), "seasons": len(np.unique(t)), "margin_cm": {}, "levels": {}, "this_flood": {}}
    for k in VER:
        e = abs(y.shift(-k) - y).values
        dentro = np.full(len(e), np.nan)
        for a in np.unique(t):  # el margen de cada temporada sale de las otras
            q = (t == a) & np.isfinite(e)
            dentro[q] = e[q] <= cuantiles(e[abs(t - a) > 1], t[abs(t - a) > 1], (R["objetivo"],))[0] + .005
        ya = e[-60:][np.isfinite(e[-60:])]
        out["margin_cm"][str(k)] = max([round(100 * float(max(cuantiles(e, t, (R["objetivo"],))[0], np.quantile(ya, .8)))), *out["margin_cm"].values()])  # ni más angosto que lo de los últimos 60 días
        out["levels"][str(k)], out["this_flood"][str(k)] = certeza(dentro, t), certeza(dentro[-60:], t[-60:])
    return out


def main():
    carpeta = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    sal = {"nota": "Generado por scripts/medir_certeza.py. pct: en qué parte de los casos pasados la realidad cayó dentro de lo que se muestra, medido sin mirar esa temporada.",
           "measured_to": str(C.H.index[-1].date()), "rivers": {}}
    f = lambda z: z and f"{z['pct']}% ({z['between'][0]}-{z['between'][1]}; {z['seasons']} t)"  # noqa: E731
    for ciudad, m in C.MODELO.items():
        sal["rivers"][ciudad] = {}
        for n, cuales in (("principal", W.nombres(m)), ("respaldo", W.nombres(m, True))):
            x = sal["rivers"][ciudad][n] = medir(ciudad, m, cuales, carpeta / f"predicho_{ciudad}.csv" if carpeta and n == "principal" else None)
            for s, v in x["situations"].items():
                print(f"{ciudad} {n} {s}: {v['days']} días, {v['seasons']} temporadas, ancho {v['width']}, más alto probado {x['highest_m']}\n   error y sesgo", {k: (v["error_cm"][str(k)]["error"], v["error_cm"][str(k)]["bias"]) for k in VER + (60,)},
                      "margen", {k: v["margin_cm"][str(k)] for k in VER}, "pico +", v["peak_extra_cm"])
                for q, c in ({"todo": v["certainty"]} | v["apart"]).items():
                    if c["levels"]["3"]:
                        print("  ", q, {k: f(c["levels"][str(k)]) for k in VER + (60,)}, "pico", f(c["peak"]), *(f"| {k}: entre fechas {f(c[k]['between'])}, no antes {f(c[k]['not_before'])}, ya para el medio {f(c[k]['by_mid'])}, error {c[k]['error_days']} d" for k in ("minus_1m", "below_evac")))
                for a, z in (v["years"] or {}).items():
                    print("   solo", a, {k: (z[str(k)]["error"], z[str(k)]["bias"], z[str(k)]["pct"], z[str(k)]["days"]) for k in VER})
            print("   esta crecida:", {k: x["this_flood"][k] for k in ("margin_cm", "tests")} if "this_flood" in x else None)
            sys.stdout.flush()
    sal["rivers"]["posadas"] = lago()
    x = sal["rivers"]["posadas"]
    print("posadas: margen", x["margin_cm"], *(f"{n} { {k: v['pct'] for k, v in x[n].items()} }" for n in ("levels", "this_flood")))
    (C.D / "certeza.json").write_text(json.dumps(sal, ensure_ascii=False) + "\n", "utf-8")


if __name__ == "__main__":
    main()
