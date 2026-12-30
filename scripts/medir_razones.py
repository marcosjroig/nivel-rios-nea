#!/usr/bin/env python3
"""Mide "Cómo llegamos a esta conclusión": cada causa de ríos, la probabilidad total y su margen. Escribe data/razones.json. Necesita numpy y pandas; no toca la red. Un minuto.

  1. Yacyretá, Itaipú e Iguazú: el agua que ESTARÍA LLEGANDO a Corrientes dentro de 10 días, ¿es menos que la que está llegando hoy? Con los días de viaje medidos: así cada causa llega a tiempo a la fecha de la conclusión.
     La regla es la que ya usa la página para Itaipú: el río en crecida y nuestra cuenta diciendo 10 % menos o más. La crecida empieza donde ya empezaba en medir_contraprueba.py (Yacyretá 20.000, Itaipú 18.000, Iguazú 4.000).
     Se eligió antes que por el porcentaje; alrededor quedan medidos los otros cortes ("cuts"), con lo que da cada uno.
  2. Paraguay: en 7 días, ¿subiría menos que en los últimos 7? Cuando la ciudad subió 20 cm o más y Concepción ya baja (el corte de "aviso_de_mas" en REGLAS.md).
  3. La probabilidad total: los días en que las dos cuentas dijeron que baja (acuerdo.py). Se mide sola: NO sale de las causas.
Todo acierto es de temporadas (julio a junio) que la cuenta no vio, sin las dos vecinas. Los caudales, con el día de atraso con que se publican. Las mediciones van redondeadas para abajo."""
import json

import numpy as np
import pandas as pd

import calibrar_lluvia as C
import lluvia as W
import medir_certeza as M
from acuerdo import SERIES as DEL_ACUERDO
from contraprueba import ARCHIVO as VIAJE
from razones_rios import ARCHIVO
from reglas import REGLAS

ESTA, K = M.ESTA, REGLAS["acuerdo"]["dias"]
RIOS_B = ("porto_primavera", "paranapanema", "ivai", "piquiri", "ivinhema", "amambai", "iguatemi")  # los que llegan a Itaipú: se suman
CRECIDA = {"yacyreta": 20000, "itaipu": 18000, "iguazu": 4000}
VECINOS = {"yacyreta": (18000, 20000, 25000, 28000), "itaipu": (16000, 18000, 20000, 22000), "iguazu": (2000, 4000)}
BAJA, BAJAS = REGLAS["evidencia"]["itaipu_baja_pct"], (5, 10, 15)
RASGOS = {"yacyreta": {"yacyreta": (1, 2, 4), "itaipu": (1, 2, 4), "iguazu": (1, 2, 4), "rios": (1, 2, 4), "itaipu_in": (1,)},
          "itaipu": {"itaipu": (1, 2, 4), "rios": (1, 2, 3, 5), "itaipu_in": (1,)}, "iguazu": {"iguazu": (1, 2, 3, 5)}}
HUECO = 2
IDX = pd.date_range("2000-01-01", C.H.index[-1])
T, TH = np.asarray(IDX.year + (IDX.month >= 7)), C.ANIO


def tapar(s):
    return s.interpolate(limit=HUECO, limit_area="inside")


def series():
    q = {k: tapar(C._q[k]).reindex(IDX) for k in ("itaipu", "itaipu_in", "iguazu", *RIOS_B)}
    y = pd.Series(C.al["yacyreta_m3s"], C.H.index, dtype=float)
    return q | {"yacyreta": tapar(y).reindex(IDX), "rios": sum(q[k] for k in RIOS_B)}


def pct(v, t):
    return {"days": len(v), "seasons": len(set(t)), "pct": int(100 * v.mean() + 1e-9), "pct_seasons": int(100 * np.mean([v[t == z].mean() for z in set(t)]) + 1e-9)} if len(v) else None


def medir(ok, q, t, dia=None):
    """dia: el lugar de cada fila en el calendario, si faltan días en el medio. {others, this_flood}: días, temporadas, casos separados por más de una semana (los días seguidos son un solo caso), % de los días y % con cada temporada pesando igual. ok: 1, 0 o nan."""
    ok, q = np.asarray(ok, float), np.asarray(q) & np.isfinite(np.asarray(ok, float))
    a, b = q & (t < ESTA), q & (t == ESTA)
    out = {"others": pct(ok[a], t[a]), "this_flood": pct(ok[b], t[b])}
    for k, z in (("others", a), ("this_flood", b)):
        if out[k]:
            n = np.flatnonzero(z) if dia is None else dia[z]
            out[k]["cases"] = int((np.diff(n) > 7).sum() + 1)
    return out


def ajustar(y, X, w, lam=1e-3):
    """Regresión con penalización: (coeficientes con todos los años, término fijo, estimación de cada día sin ver su temporada ni las vecinas)."""
    ok = np.isfinite(X).all(1)

    def resolver(g):
        mu, sd, p = X[g].mean(0), X[g].std(0) + 1e-9, w[g] / w[g].sum()
        Z = (X[g] - mu) / sd
        mz, my = p @ Z, p @ y[g]
        b = np.linalg.solve(((Z - mz) * p[:, None]).T @ (Z - mz) + lam * np.eye(X.shape[1]), ((Z - mz) * p[:, None]).T @ (y[g] - my))
        return b / sd, my - (mz + mu / sd) @ b
    g, e = ok & np.isfinite(y), np.full(len(y), np.nan)
    for z in np.unique(T):
        c, i = resolver(g & (abs(T - z) > 1))
        q = ok & (T == z)
        e[q] = X[q] @ c + i
    return *resolver(g), e


def un_rio(n, S, viaje):
    llega = sum(p * S[n].shift(int(d)) for d, p in viaje.items())
    y = llega.shift(-K) - llega
    nombres = [(s, d) for s, ds in RASGOS[n].items() for d in ds]
    X = np.column_stack([S[s].shift(d) for s, d in nombres] + [S[n].shift(int(d)) for d in viaje])
    coef, fijo, e = ajustar(y.values, X, np.where(llega > .75 * CRECIDA[n], 4., 1.))
    junto = {}  # la misma cuenta escrita con las series que se publican, para contraprueba.lineal
    for (s, d), x in zip(nombres + [(n, int(d)) for d in viaje], coef):
        for r in RIOS_B if s == "rios" else (s,):
            junto[f"{r}:{d}"] = junto.get(f"{r}:{d}", 0) + x
    ok, a = (y < 0).astype(float).where(y.notna()), llega.values
    con = lambda c, b: (a > c) & (e <= -b / 100 * a)  # noqa: E731
    alto = np.isfinite(e + y.values) & (a > CRECIDA[n])
    out = {"series": n, "days_ahead": K, "when": {"from_m3s": CRECIDA[n], "drop_pct": BAJA}, "arrives": viaje, "features": list(junto), "coef": [float(f"{x:.6g}") for x in junto.values()], "intercept": float(f"{fijo:.6g}"),
           **medir(ok, con(CRECIDA[n], BAJA), T), "without_condition": medir(ok, a > CRECIDA[n], T),
           "error_m3s": {"ours": round(float(abs(e - y.values)[alto].mean())), "same_as_today": round(float(abs(y.values)[alto].mean()))},
           "cuts_tried": len(VECINOS[n]) * len(BAJAS), "cuts": [{"from_m3s": c, "drop_pct": b, **medir(ok, con(c, b), T)} for c in VECINOS[n] for b in BAJAS]}
    medio = float(np.nanmean(S[n]))
    out["unclear"] = {"what": f"trae más que su promedio de todos los años ({medio:.0f} m³/s) y no se cumple la regla", **medir(ok, (a > medio) & np.isfinite(e) & ~con(CRECIDA[n], BAJA), T)}
    if n == "yacyreta":  # en caso de que...: con la lluvia que cayó de verdad en Misiones en los 7 días siguientes
        m = C.L["misiones"].rolling(7).sum().shift(-7).reindex(IDX).values
        out["if_rain_misiones"] = [{"over_mm": x, "more": medir(ok, con(CRECIDA[n], BAJA) & (m > x), T), "less": medir(ok, con(CRECIDA[n], BAJA) & (m <= x), T)} for x in (40, 60, 80)]
    return out


def paraguay():
    R = REGLAS["aviso_de_mas"]["baja_arriba_cm"]
    H, c = C.A.interpolate(limit=HUECO, limit_area="inside"), C.A["concepcion"].interpolate(limit=HUECO, limit_area="inside")
    baja = c.rolling(15, min_periods=11).max() - c
    x = {}
    for n in ("clorinda", "asuncion", "formosa"):
        h = H[n]
        antes, despues = h - h.shift(7), h.shift(-7) - h
        ok = (despues < antes).astype(float).where((despues - antes).notna())
        regla = lambda s, b: np.asarray((antes >= s / 100 - 1e-9) & (baja >= b / 100 - 1e-9) & (c < c.shift(1)))  # noqa: B023, E731
        q, alto = regla(20, R), np.asarray(h >= h[TH < ESTA].quantile(.9))
        lo = despues[q & alto & (TH < ESTA)].dropna()
        x[n] = {**medir(ok, q, TH), "without_condition": medir(ok, antes >= .2 - 1e-9, TH), "high_river": medir(ok, q & alto, TH), "falling_in_7": medir((despues < 0).astype(float).where(despues.notna()), q & alto, TH),
                "high_river_next7_cm": [round(100 * float(v)) for v in lo.quantile([.1, .5, .9])], "cuts": [{"rise_cm": s, "drop_cm": b, **medir(ok, regla(s, b), TH)} for s in (10, 20, 40) for b in (5, 10, 20)]}
    return {"days_ahead": 7, "when": {"rise_cm": 20, "drop_cm": R}, "cuts_tried": 9, "cities": x}


def deja_de_subir():
    """¿Cuántos días después del máximo de Concepción deja de subir la ciudad? Como se sabría ese día: Concepción ya bajó drop_cm desde su máximo de 14 días, hace max_days_known días o menos, y la ciudad todavía sube.
    Un caso por crecida. 'Deja de subir': el punto más alto antes de bajar stops_cm. days: entre cuántos días, 8 de cada 10; checked: probado con las otras temporadas, sin las vecinas."""
    W_ = {"upstream_from_m": 5.5, "drop_cm": 10, "max_days_known": 7, "rising_3_days_cm": 5, "below_mark_m": 1}
    con, ix, out = C.H["concepcion"].values, C.H.index, {}

    def marca(ciudad):
        if ciudad in C.MODELO:
            return C.MODELO[ciudad]["evac_m"]
        m = C.MODELO["clorinda"]["evac_m"]  # Asunción no tiene marca en la cuenta: la de Clorinda, corrida lo que suele haber entre los dos puertos
        return m + float((C.H[ciudad] - C.H["clorinda"])[C.H["clorinda"] > m].median())

    def alturas(ciudad):
        """Formosa no tiene altura diaria antes de 2006: hasta 2005 va la de Alberdi, enfrente. Acá solo importa CUÁNDO deja de subir, no la altura exacta."""
        y = C.H[ciudad]
        if ciudad == "formosa":
            a = json.loads((C.D / "alturas_alberdi.json").read_text("utf-8"))
            y = y.combine_first(C.pd.Series(a["levels"], C.pd.date_range(a["from"], periods=len(a["levels"])), dtype=float)[:"2005"].reindex(y.index))
        return y.values

    def casos(ciudad, w):
        y, ult, filas, desde = alturas(ciudad), -99, [], marca(ciudad) - w["below_mark_m"]
        for i in range(20, len(ix)):
            v = con[i - 14:i + 1]
            if not np.isfinite(v).all() or not np.isfinite(y[i - 3:i + 1]).all():
                continue
            j = i - int(np.argmax(v[::-1]))
            if con[j] < w["upstream_from_m"] or con[j] - con[i] < w["drop_cm"] / 100 - 1e-9 or con[i] > con[i - 1] or i - j > w["max_days_known"] or j - ult <= 20 or y[i] - y[i - 3] < w["rising_3_days_cm"] / 100 - 1e-9 or y[i] < desde:
                continue
            ult, f = j, y[i:i + 61]
            if np.isfinite(f).all() and len(f) == 61:
                mx = np.maximum.accumulate(f)
                b = np.flatnonzero(mx - f >= .1 - 1e-9)
                d = int(np.argmax(f[:b[0] + 1])) if len(b) else 60
                filas.append((TH[i], d + i - j, bool(f[:46].max() > f[d] + .005 if d < 46 else False), str(ix[j].date()), con[j]))
        return filas

    def borde(d, t):
        a, b = M.cuantiles(d.astype(float), t, (.1, .9))
        return int(np.floor(a)), int(np.ceil(b))

    def resumen(ciudad, w):
        f = casos(ciudad, w)
        t, d = np.array([x[0] for x in f]), np.array([x[1] for x in f])
        if len(f) < 3:
            return None
        en = [(a, lo <= x <= hi, x > hi) for a, x in zip(t, d) if len(set(t[abs(t - a) > 1])) >= 5 for lo, hi in [borde(d[abs(t - a) > 1], t[abs(t - a) > 1])]]
        v, tt = np.array([x[1] for x in en], float), np.array([x[0] for x in en])
        r = {"days": borde(d, t), "middle": int(np.median(d)), "cases": len(f), "seasons": len(set(t)), "highest_upstream_m": round(float(max(x[4] for x in f)), 2), "rose_again_later": sum(x[2] for x in f), "checked": pct(v, tt), "late": int(sum(x[2] for x in en))}
        if r["checked"]:
            r["checked"]["cases"] = r["checked"].pop("days")
        return r | {"list": [[x[3], int(x[1])] for x in f]}
    for ciudad in ("clorinda", "asuncion", "formosa"):
        r = resumen(ciudad, W_)
        r["cuts"] = [{"upstream_from_m": a, "drop_cm": b, "below_mark_m": c} | {k: z[k] for k in ("days", "cases", "seasons", "checked")} for a in (5, 5.5, 6) for b in (5, 10, 20) for c in (0, 1) for z in [resumen(ciudad, W_ | {"upstream_from_m": a, "drop_cm": b, "below_mark_m": c})] if z]
        out[ciudad] = r | {"from_m": round(marca(ciudad) - W_["below_mark_m"], 2), "cuts_tried": len(r["cuts"])}
    return {"when": W_, "stops_cm": 10, "cities": out}


def total():
    v = json.loads(VIAJE.read_text("utf-8"))["travel"]
    q = {n: C._q[n].interpolate(limit=3, limit_area="inside").reindex(C.H.index).shift(1) for n in DEL_ACUERDO}
    dq = sum(p * (q[n].shift(max(0, int(d) - 1 - K)) - q[n].shift(int(d) - 1)) for n in q for d, p in v[n]["high"].items())
    con = C.A["concepcion"].interpolate(limit=HUECO, limit_area="inside")
    arriba = np.asarray((con.rolling(15, min_periods=11).max() - con >= REGLAS["aviso_de_mas"]["baja_arriba_cm"] / 100 - 1e-9) & (con < con.shift(1)))
    clo, mis = C.H["clorinda"] - C.H["clorinda"].shift(7), C.L["misiones"].rolling(7).sum().shift(-7)
    out, tip = {}, C.tipica
    for c in ("corrientes", "paso_patria", "itati"):
        m, y = C.MODELO[c], C.H[c]
        cols = W.opciones(m)[0][1]
        dias = np.array(y >= m["evac_m"] - 1) & C.matriz([x for x in cols if x[0] != "f" and not C.usa_caudal(x)]).notna().all(axis=1).values & dq.notna().values
        t, h, r = TH[dias], y.values[dias], M.realidad(y, dias)[:, K - 1]
        p = M.caminos(m, cols, dias)[:, K - 1]
        C.tipica = C.cayo  # la misma cuenta sabiendo la lluvia: el margen que queda aunque la lluvia sea justo la supuesta
        try:
            ps = M.caminos(m, cols, dias)[:, K - 1]
        finally:
            C.tipica = tip
        ok, n = np.where(np.isfinite(r), r < h, np.nan), np.flatnonzero(dias)
        contar = lambda q: medir(ok, q, t, n)  # noqa: B023, E731
        dos, sube, llueve = (p <= h - REGLAS["acuerdo"]["baja_cm"] / 100) & (dq.values[dias] < 0), clo.values[dias], mis.values[dias]
        e = lambda x, z: None if not (z & np.isfinite(x)).any() else [round(100 * float(a)) for a in M.cuantiles(x[z], t[z], (.1, .9))]  # noqa: B023, E731
        o, f = dos & (t < ESTA), dos & (t == ESTA)
        poco = (ps - h > -.20) & (ps - h <= -.05)
        out[c] = {"both": contar(dos), "any": contar(np.ones(len(h), bool)), "margin_cm": {"others": e(r - p, o), "this_flood": e(r - p, f)}, "margin_knowing_rain_cm": {"others": e(r - ps, o), "this_flood": e(r - ps, f)},
                  "changed_cm": {"others": e(r - h, o), "this_flood": e(r - h, f)},
                  "paraguay_rising": [{"rise_cm": s, **contar(dos & (sube >= s / 100 - 1e-9))} for s in (5, 20, 40)], "paraguay_rising_but_falling_upstream": contar(dos & (sube >= .2 - 1e-9) & arriba[dias]), "paraguay_not_rising": contar(dos & (sube < .05)),
                  "if_rain_misiones": [{"over_mm": x, "more": contar(dos & (llueve > x)), "less": contar(dos & (llueve <= x))} for x in (40, 60, 80)],
                  "small_drop_knowing_rain": {"what": "sabiendo la lluvia, la cuenta daba entre 5 y 20 cm menos: ¿bajó?", **contar(poco & (dq.values[dias] < 0))}}
        print(c, json.dumps(out[c], ensure_ascii=False), flush=True)
    return {"days_ahead": K, "rivers": out}


def main():
    S, v = series(), json.loads(VIAJE.read_text("utf-8"))["travel"]
    with np.errstate(all="ignore"):
        cau = {n: un_rio(n, S, v[n]["high"]) for n in RASGOS} | {"paraguay": paraguay()}
    for n, x in cau.items():
        print(n, json.dumps({k: w for k, w in x.items() if k not in ("features", "coef", "cuts")}, ensure_ascii=False))
    sal = {"note": "Generado por scripts/medir_razones.py. others: temporadas que la cuenta no vio, sin las vecinas. this_flood: esta crecida, aparte. cases: veces separadas por más de una semana. without_condition: lo mismo sin mirar la causa, solo con el río así de alto. "
                   "cuts: los otros cortes medidos. La probabilidad total se mide sola: no es el promedio ni el producto de las causas, que en parte miran la misma agua",
           "measured_at": str(C.H.index[-1].date()), "causes": cau, "stop_rising": deja_de_subir(), "total": total()}
    for c, x in sal["stop_rising"]["cities"].items():
        print("deja de subir", c, {k: v for k, v in x.items() if k != "cuts"})
    ARCHIVO.write_text(json.dumps(sal, ensure_ascii=False, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    main()
