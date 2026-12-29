#!/usr/bin/env python3
"""¿Se cumple la frase "seguiría sobre la marca de evacuación por lo menos hasta el día tal"?
Necesita numpy y pandas. Tarda menos de un minuto. Escribe data/frase.json.

Cómo se prueba, para no hacer trampa:
  1. El día es el anterior al "como pronto" de la página: cuando la chance de bajar de la marca llega a 1 de cada 10 (REGLAS.md, "bordes_del_rango").
  2. Esa chance se simula para cada temporada con los errores de las otras, sin las vecinas y sin saber la lluvia que venía. Cada temporada pesa igual.
  3. Vale el acierto más bajo entre todos los años, el Paraguay alto, los El Niño fuertes y esta crecida.
  4. No se dice un plazo más largo que los que se probaron en bastantes temporadas.
También muestra qué pasaría avanzando más (chance de 2 o 3 de cada 10): se gana cerca de un día y se acierta menos, por eso no se usa.
"""
import json

import numpy as np

import calibrar_lluvia as C
import lluvia as W
import medir_certeza as M
from reglas import REGLAS

F, R, HASTA = REGLAS["frase"], REGLAS["certeza"], REGLAS["horizonte_maximo_dias"]
TOPES = (R["bordes_del_rango"][0], .2, .3)  # el primero es el que usa la página


def grupos(x, t, paraguay):
    """Acierto en todos los días y en los casos difíciles. x: 1 si se cumplió, 0 si no, nan si no se dijo nada."""
    g = {"all": x, "high_paraguay": np.where(paraguay, x, np.nan), "strong_nino": np.where(np.isin(t, M.FUERTES), x, np.nan), "this_flood": np.where(t == M.ESTA, x, np.nan)}
    return {n: M.certeza(v, t) for n, v in g.items()}


def peor(g):
    """El acierto más bajo de los grupos con casos suficientes."""
    minimo = {"all": 1, "high_paraguay": R["temporadas_para_mostrar"], "strong_nino": 3, "this_flood": 1}
    if not g["all"]:
        return None
    return min(c["pct"] for n, c in g.items() if c and c["seasons"] >= minimo[n] and (n != "this_flood" or c["days"] >= R["dias_minimos_esta_crecida"]))


def dichos(P, Y, t, d0, evac, ch):
    """Para cada tope, hasta qué día se diría que sigue sobre la marca y si se cumplió."""
    cruza, real = M.primero(P, evac, d0), M.primero(Y, evac)
    ve = np.cumsum(np.isfinite(Y), 1) / M.DIAS >= .9
    for p in TOPES:
        n = np.minimum(np.minimum(M.dia_en(ch, p), cruza) - 1, HASTA).astype(int)
        pide = min(R["temporadas_para_mostrar"], len(np.unique(t[n >= F["dias_minimos"]])))
        largo = max((d for d in range(F["dias_minimos"], HASTA + 1) if len(np.unique(t[n >= d])) >= max(pide, 1)), default=0)
        n = np.minimum(n, largo)
        sirve = (n >= F["dias_minimos"]) & (ve[np.arange(len(n)), np.maximum(n, 1) - 1] | (real <= n))
        yield p, n, np.where(sirve, real > n, np.nan), largo


def medir(m, cuales):
    y, evac = C.H[m["propio"]], m["evac_m"]
    dias = (C.matriz([c for c in cuales if not c.startswith("f:")]).notna().all(axis=1) & (y >= evac - 1)).values
    P, Y, h0, t = M.caminos(m, cuales, dias), M.realidad(y, dias), y.values[dias], C.ANIO[dias]
    ch, d0, q = M.chances(P, Y, t, M.picos(P, Y, h0)[1], np.full(len(P), float(evac))), M.picos(P, Y, h0)[1], h0 >= evac  # se simula igual que en la página; se mide solo sobre la marca
    P, Y, t, ch, d0, dias = P[q], Y[q], t[q], ch[q], d0[q], np.flatnonzero(dias)[q]
    paraguay = C.H["clorinda"].values[dias] >= C.MODELO["clorinda"]["evac_m"] if m.get("frenado") else np.zeros(len(P), bool)
    out = None
    for p, n, x, largo in dichos(P, Y, t, d0, evac, ch):
        g, dicho = grupos(x, t, paraguay), np.isfinite(x)
        # a dos semanas o más se acierta menos: también cuenta ese acierto
        lejos = M.certeza(np.where(n >= 14, x, np.nan), t)
        print(f"   chance {p}: se cumplió {peor(g)} %, en promedio {n[dicho].mean() if dicho.any() else 0:.1f} días,", {k: v and (v["pct"], v["days"], v["seasons"]) for k, v in g.items()}, "14 o más:", lejos and (lejos["pct"], lejos["seasons"]), flush=True)
        out = out or {"max_days": largo, "pct": peor(g), "seasons": (g["all"] or {}).get("seasons", 0), "tested": g, "tested_14_days_or_more": lejos}
    return out


def main():
    sal = {"nota": "Generado por scripts/medir_frase.py. pct: en qué parte de los casos se cumplió la frase, el menor de los grupos con casos suficientes.", "rivers": {}}
    for ciudad, m in C.MODELO.items():
        sal["rivers"][ciudad] = {}
        for n, cuales in W.opciones(m):
            print(ciudad, n)
            sal["rivers"][ciudad][n] = medir(m, cuales)
    (C.D / "frase.json").write_text(json.dumps(sal, ensure_ascii=False) + "\n", "utf-8")


if __name__ == "__main__":
    main()
