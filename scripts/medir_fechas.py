#!/usr/bin/env python3
"""¿Qué tan buenas son las fechas estimadas? Las mide con el puntaje de Brier y guarda los errores con que la página simula.
Necesita numpy y pandas. Tarda cerca de un minuto. Escribe data/fechas.json.

Brier: para cada día probado y cada plazo, (chance que dijo - lo que pasó)², con 1 si ya había bajado y 0 si no. 0 es perfecto; decir siempre 5 de cada 10 da 0,25.
"Mejora" es cuánto baja ese puntaje contra otra cuenta: 1 es perfecto, 0 da igual, negativo es peor.

Cómo se prueba, para no hacer trampa:
  1. Cada temporada se estima y se simula sin mirarla, ni a ella ni a las vecinas, y sin saber la lluvia que venía.
  2. Cada temporada pesa igual: una crecida de 200 días es una sola crecida.
  3. Se compara con la cuenta anterior (chance_anterior) y con decir siempre la frecuencia histórica.
"""
import json

import numpy as np

import calibrar_lluvia as C
import lluvia as W
import medir_certeza as M
from reglas import REGLAS

R, HASTA, FIN = REGLAS["certeza"], REGLAS["horizonte_maximo_dias"], REGLAS["fecha_estimada"]["hasta_dia"]
ANTES = (7, 10, 14, 16, 21, 30, 45, 60, 75, 90, 120)  # plazos con que la cuenta anterior armaba su chance (llegaba a 60: acá se la estira a 120)


def chance_anterior(P, Y, t, d0, nivel, paraguay):
    """La chance que se publicaba hasta el 29/12/2026: los errores del nivel más bajo, plazo por plazo, unidos con rectas."""
    MP, MY = M.minimo_desde(P, d0), M.minimo_desde(Y, d0)
    ve = (np.cumsum(np.isfinite(Y), 1) / M.DIAS >= .9) & np.isfinite(Y)
    lo = np.zeros((len(P), len(ANTES)))
    for a in np.unique(t):
        yo = t == a
        for j, d in enumerate(ANTES):
            e, x, sale = (MY - MP)[:, d - 1], (nivel - MP[:, d - 1])[yo], []
            for solo in (np.ones(len(P), bool), paraguay):
                q = (abs(t - a) > 1) & ve[:, d - 1] & (d0 <= d) & solo
                tt, inv, c = np.unique(t[q], return_inverse=True, return_counts=True)
                if len(tt) >= R["temporadas_para_mostrar"]:
                    o = np.argsort(e[q])
                    p = np.r_[0, np.cumsum((1 / c)[inv][o])][np.searchsorted(e[q][o], x + .005, "right")] / len(tt)
                    sale.append(p if solo.all() else np.where(paraguay[yo], p, sale[0]))
            if sale:
                lo[yo, j] = np.min(sale, 0) * (d0[yo] <= d)
    lo, d0, out = np.maximum.accumulate(lo, 1), np.maximum(d0, 1), np.zeros((len(P), len(M.DIAS)))
    for i, p in enumerate(lo):
        q = np.array(ANTES) > d0[i]
        if q.any():
            out[i] = np.interp(M.DIAS, np.r_[d0[i], np.array(ANTES)[q]], np.r_[0, p[q]])
    return out


def frecuencia(real, t, entera):
    """Lo que daría no mirar el río: en qué parte de los días parecidos de otras temporadas ya había bajado."""
    out = np.zeros((len(t), len(M.DIAS)))
    for a in np.unique(t):
        q = (abs(t - a) > 1) & entera
        if q.any():
            _, inv, c = np.unique(t[q], return_inverse=True, return_counts=True)
            w = (1 / c)[inv]
            out[t == a] = ((real[q][:, None] <= M.DIAS) * w[:, None]).sum(0) / w.sum()
    return out


def estimar(ch, curva, metro=None, abajo=False):
    """Igual que fechas.estimar, para muchos días a la vez. 999: no hay. metro: (fecha, días que se corrió) de un metro menos. abajo: si la marca está más abajo que eso."""
    a, z = R["bordes_del_rango"]
    medio, desde, hasta = (M.dia_en(ch, p) for p in (.5, a, z))
    en, hay = curva <= HASTA, (curva <= HASTA) | (medio < 999)
    d = np.where(en, curva, np.maximum(medio, HASTA + 1))
    if metro:
        d = np.where(abajo & (metro[0] < 999), np.maximum(np.maximum(d, metro[0]), np.where(en, 0, medio + metro[1])), d)
    d = np.where(hay & (d <= FIN), d, 999)
    return (d, np.minimum(desde, d), np.where(hasta < 999, np.maximum(hasta, d), 999)), (d, np.where(medio < 999, d - medio, 0))


def brier(ch, paso):
    return (ch[:, np.array(M.GR) - 1] - paso) ** 2


def media(x, t):
    """Promedio donde cada temporada pesa igual."""
    s = M.por_temporada(np.asarray(x, float), t)
    return float(s.mean()) if len(s) else np.nan


def resumen(detalle, q, t, ch, antes, frec, paso, real, d, a, z, da, entera):
    """Todo lo medido en los días q. Las fechas se miden solo donde se conocen los 120 días siguientes."""
    B = [np.where(q[:, None], brier(x, paso), np.nan) for x in (ch, antes, frec)]
    T = np.repeat(t[:, None], paso.shape[1], 1)
    por = [M.por_temporada(M.promedio(b), t) for b in B]
    if not len(por[0]):
        return None
    n, v, f = (float(x.mean()) for x in por)
    gana = (por[1] - por[0]).values
    e = q & entera
    x = np.minimum(real, FIN + 1)
    err = lambda dd: round(media(np.where(e & (dd < 999), abs(x - np.minimum(dd, FIN + 1)), np.nan), t), 1) if (e & (dd < 999)).any() else None  # noqa: E731
    pct = lambda v: round(100 * media(np.where(e, v, np.nan), t)) if e.any() else None  # noqa: E731
    dice = np.floor(ch[:, np.array(M.GR) - 1] * 10 + 1e-6).clip(0, 9)
    tabla = {}
    for k in range(10):
        c = q[:, None] & np.isfinite(paso) & (dice == k)
        if c.any():
            m = lambda v: round(100 * media(np.where(c, v, np.nan).ravel(), T.ravel()))  # noqa: E731, B023
            tabla[k] = [m(ch[:, np.array(M.GR) - 1]), m(paso), int(c.any(1).sum()), len(np.unique(T[c]))]
    mas = {"by_days": {str(k): [round(media(b[:, j], t), 3) for b in B] for j, k in enumerate(M.GR) if np.isfinite(B[0][:, j]).any()}, "said_happened": tabla} if detalle else {}
    return {"days": int(np.isfinite(B[0]).any(1).sum()), "seasons": len(por[0]), "brier": round(n, 4), "brier_before": round(v, 4), "brier_frequency": round(f, 4),
            "skill_before": round(1 - n / v, 2) if v else None, "skill_frequency": round(1 - n / f, 2) if f else None,
            "wins_pct": round(100 * float((np.random.default_rng(1).choice(gana, (4000, len(gana))).mean(1) > 0).mean())),
            "dates": {"days": int(e.sum()), "seasons": len(np.unique(t[e]))}, "with_date": pct(d < 999), "error_days": err(d), "error_days_before": err(da),
            "in_range": pct((real >= a) & (real <= np.where(z < 999, z, 9999))), "earlier": pct(real < a), "later": pct(real > np.where(z < 999, z, 9999)),
            "width_days": pct((np.minimum(z, FIN + 1) - np.minimum(a, FIN + 1)) / 100)} | mas


def medir(ciudad, m, cuales):
    y, evac = C.H[m["propio"]], m["evac_m"]
    dias = (C.matriz([c for c in cuales if not c.startswith("f:")]).notna().all(axis=1) & (y > evac - REGLAS["probado_desde_m_bajo_evacuacion"])).values
    P, Y, h, t = M.caminos(m, cuales, dias), M.realidad(y, dias), y.values[dias], C.ANIO[dias]
    paraguay = C.H["clorinda"].values[dias] >= C.MODELO["clorinda"]["evac_m"] if m.get("frenado") else np.zeros(len(P), bool)
    pico, d0, _ = M.picos(P, Y, h)
    out = {"members": {}, "tested": {}}
    for grupo, q in (("alto", h >= evac - 1), ("resto", h < evac - 1)):
        p, r, tt, dd, py = P[q], Y[q], t[q], d0[q], paraguay[q]
        f, E = M.miembros(p, r, tt)
        out["members"][grupo] = {str(a): E[tt[f] == a].astype(int).tolist() for a in np.unique(tt[f])}
        entera, metro, out["tested"][grupo] = np.isfinite(r).sum(1) >= .9 * FIN, None, {}
        entera &= np.isfinite(r[:, -1])
        for clave, nivel in M.objetivos(pico[q], evac).items():
            vale = np.isfinite(nivel)
            ch, paso = M.chances(p, r, tt, dd, nivel), M.cumplio(r, dd, nivel)
            real, curva = M.primero(r, nivel, dd), M.primero(p, nivel, dd)
            ok = entera & vale
            antes, frec = chance_anterior(p, r, tt, dd, nivel, py), frecuencia(real, tt, ok)
            (d, a, z), metro = estimar(ch, curva, metro, nivel <= pico[q] - 1)
            da = np.where(curva <= HASTA, curva, M.dia_en(antes, .5))  # lo más parecido a una fecha que se podía sacar antes
            uno = lambda s, detalle=False: resumen(detalle, s & vale, tt, ch, antes, frec, paso, real, d, a, z, da, ok)  # noqa: E731, B023
            todo = np.ones(len(tt), bool)
            out["tested"][grupo][clave] = {"all": uno(todo, True), "high_paraguay": uno(py) if py.any() else None, "strong_nino": uno(np.isin(tt, M.FUERTES)), "this_flood": uno(tt == M.ESTA)}
    return out


def main():
    sal = {"nota": "Generado por scripts/medir_fechas.py. members: errores de la cuenta en cm, por temporada, con que se simulan los caminos. tested: puntaje de Brier y acierto de las fechas, sin mirar la temporada probada ni las vecinas. in_range, earlier, later: en qué parte de los casos la fecha real cayó en el rango, antes o después.",
           "days": M.FE["dias_del_error"], "measured_to": str(C.H.index[-1].date()), "rivers": {}}
    for ciudad, m in C.MODELO.items():
        sal["rivers"][ciudad] = {}
        for n, cuales in W.opciones(m):
            x = sal["rivers"][ciudad][n] = medir(ciudad, m, cuales)
            for g, v in x["tested"].items():
                for k, z in v.items():
                    for s, r in z.items():
                        if r and (n == "principal" or s == "all"):
                            print(ciudad, n, g, k, s, {a: b for a, b in r.items() if a not in ("by_days", "said_happened")}, flush=True)
                            if s == "all" and n == "principal":
                                print("    por plazo (ahora, antes, frecuencia)", r["by_days"], "\n    dijo, pasó, días, temporadas", r["said_happened"])
    (C.D / "fechas.json").write_text(json.dumps(sal, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")


if __name__ == "__main__":
    main()
