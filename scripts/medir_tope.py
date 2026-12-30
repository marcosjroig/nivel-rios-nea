"""El punto más alto: qué altura no pasó el río 8 de cada 10 veces o más. Escribe data/tope.json. Necesita numpy, pandas y scipy.

    python scripts/medir_tope.py

Lo que se le suma a la curva se agranda hasta que se cumpla 8 de cada 10 veces en TODO esto a la vez, sin mirar cada temporada (ni sus vecinas):
los días de esa situación, esos días con el Paraguay alto, y esta crecida. Se mira el punto más alto de los 30 días siguientes.
En esta crecida cuenta como falla todo día en que el río ya pasó el tope, aunque no se hayan cumplido los 30 días.
"""
from __future__ import annotations

import json

import numpy as np

import medir_certeza as M
from medir_certeza import C, ESTA, REGLAS, R, W

PIDE, ANCHOS = 80, [round(x, 2) for x in np.arange(.80, .985, .01)]


def prueba(real, pico, t, ancho):
    """1 si el río no pasó el tope, 0 si lo pasó: el margen de cada temporada sale de las otras."""
    extra = np.empty(len(pico))
    for a in np.unique(t):
        q = abs(t - a) > 1
        extra[t == a] = max(0, M.cuantiles((real - pico)[q], t[q], (ancho,))[0])
    return extra


def medir(ciudad, m, cuales):
    y, evac = C.H[m["propio"]], m["evac_m"]
    dias = (C.completos(cuales) & (y > evac - REGLAS["probado_desde_m_bajo_evacuacion"])).values
    P, Y, h0, t = M.caminos(m, cuales, dias), M.realidad(y, dias), y.values[dias], C.ANIO[dias]
    py = C.H["clorinda"].values[dias] >= C.MODELO["clorinda"]["evac_m"] if m.get("frenado") else np.zeros(len(P), bool)
    clase, out = np.where(h0 >= evac, 0, np.where(h0 >= evac - 1, 1, 2)), {}
    for j, s in enumerate(M.SITUACIONES):
        q = clase == j
        if len(np.unique(t[q & (t < ESTA)])) < R["temporadas_minimas"]:
            q = clase <= 1
        pico, _, real = M.picos(P[q], Y[q], h0[q])
        hasta_hoy = np.maximum(np.where(np.isfinite(Y[q][:, :30]), Y[q][:, :30], -99).max(1), h0[q])
        tt, sale = t[q], None
        for ancho in ANCHOS:
            tope = pico + prueba(real, pico, tt, ancho) + .005
            bien = np.where(np.isfinite(real), real <= tope, np.nan)
            v = {"all": M.certeza(bien, tt), "high_paraguay": M.certeza(np.where(py[q], bien, np.nan), tt) if py[q].any() else None}
            e = tt == ESTA
            v["this_flood"] = {"days": int(e.sum()), "passed": int((hasta_hoy > tope)[e].sum()), "closed": int(np.isfinite(real[e]).sum())} if e.any() else None
            f = v["this_flood"]
            ok = all(x is None or x["pct"] >= PIDE for x in (v["all"], v["high_paraguay"])) and (not f or f["passed"] <= .2 * f["days"])
            sale = {"extra_cm": round(100 * float(max(0, M.cuantiles(real - pico, tt, (ancho,))[0]))) if ok else None, "width": ancho, "seasons": len(np.unique(tt[np.isfinite(real)])), **v}
            if ok:
                break
        out[s] = sale
    return out


def main():
    sal = {"nota": "Generado por scripts/medir_tope.py. extra_cm: lo que se le suma al punto más alto de la curva para que se cumpla 8 de cada 10 veces; null: no se pudo.", "measured_to": str(C.H.index[-1].date()), "rivers": {}}
    for ciudad, m in C.MODELO.items():
        sal["rivers"][ciudad] = {n: medir(ciudad, m, cuales) for n, cuales in W.opciones(m)}
        for n, x in sal["rivers"][ciudad].items():
            for s, v in x.items():
                print(ciudad, n, s, v, flush=True)
    (C.D / "tope.json").write_text(json.dumps(sal, ensure_ascii=False) + "\n", "utf-8")


if __name__ == "__main__":
    main()
