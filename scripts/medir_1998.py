#!/usr/bin/env python3
"""Prueba hacia atrás: ¿qué habría dicho la cuenta de hoy en 1983, 1992, 1998, 2016 y esta crecida? ¿Y la primera versión de la página?
Necesita numpy y pandas. Escribe data/prueba_1998.json. Unos minutos, con un programa por ciudad.

  python scripts/medir_1998.py [carpeta]
     carpeta con v1/scripts y v1/data (los archivos del commit a10590c) y 26605.json (caudal de Andresito, INA). Sin ella, no se compara con la primera versión.

La cuenta es la de producción (medir_certeza.caminos), sin tocar. Lo que cambia es lo que se le deja ver:
  1. Pesos, lluvia típica, alturas del medio, topes y márgenes se rehacen sin la temporada probada ni las dos vecinas.
  2. Caudales de Brasil y lluvia medida: con 2 días de atraso. El Niño: 50 días. Un puerto sin lectura ese día: el día no se prueba y se cuenta.
  3. La realidad es siempre una lectura, nunca un hueco completado.
Lluvia futura, tres casos que no se mezclan: 'typical' (la normal de la época: la que vale), 'forecast' (la que se pronosticó de verdad ese día) y 'fallen' (la que cayó: un techo, nadie la podía saber)."""
import importlib
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

import calibrar_lluvia as C
import lluvia as W
import medir_certeza as M
from reglas import REGLAS

PLAZOS, ESTA, HORAS = (1, 3, 7, 10, 14, 30), M.ESTA, "T00:00:00-03:00"
PERIODOS = {"1982-83": ("1982-10-01", "1983-09-30"), "1992": ("1992-04-01", "1992-09-30"), "1998": ("1998-02-01", "1998-07-31"), "2015-16": ("2015-10-01", "2016-06-30"),
            "this_flood": ("2026-10-15", "2026-12-31"), "low_river_2026": ("2026-01-01", "2026-10-14")}
CASOS = ("1982-83", "1992", "1998", "2015-16")
CIUDADES = ("corrientes", "paso_patria", "itati", "clorinda", "asuncion", "formosa")
V1_DESDE = "2006-02-01"  # la primera versión pide Formosa, Andresito e Itaipú: antes no se puede correr
MIN_CAMBIO, CERCA_DEL_MAXIMO = .05, 7

_Ajuste, _cuentas, _tipica = C.Ajuste, C.cuentas, C.tipica
CLIMA, MEDIANAS, NADA = C.CLIMA, C.MEDIANAS, {}
AREA = C.areas


class Una(_Ajuste):
    """La de siempre, pero guarda lo ya armado y puede no ver, además, otras temporadas."""
    guardadas, tapadas = {}, ()

    def __new__(cls, m, cuales, k, desde=None):
        return cls.guardadas.setdefault((m["propio"], tuple(cuales), k, desde), super().__new__(cls))

    def __init__(self, *a):
        if not hasattr(self, "t"):
            super().__init__(*a)

    def sin(self, temporadas=()):
        return super().sin((*temporadas, *self.tapadas))


# ------------------------------------------------------------ lo que se podía saber
def previstos():
    """{grupo: tabla fecha x día 1..15} con la lluvia que se pronosticó de verdad. Primero NOAA GEFS; si ese día no hay, NOAA GFS por tramos."""
    ap = C.leer("aprendizaje_prevista.json")["runs"]
    v = C.leer("pronosticos_viejos.json")
    z = {n: i for i, n in enumerate(v["zonas"])}
    zona = {"iguazu": "iguazu_afluente"}
    out = {}
    for g, ids in W.GRUPOS.items():
        t = {d: x[g] for d, x in ap.items() if g in x and None not in x[g]}
        for d, x in v["noaa"].items():
            if d not in t:
                a = np.average([x[z[zona.get(i, i)]] for i in ids], axis=0, weights=[AREA[i] for i in ids])
                t[d] = [a[0] / 3] * 3 + [a[1] / 4] * 4 + [a[2] / 8] * 8
        T = pd.DataFrame(t).T
        T.index = pd.to_datetime(T.index)
        T = T.sort_index().reindex(C.H.index)
        ayer = T.shift(1).shift(-1, axis=1)  # la de ayer, un día corrida: 14 días
        out[g] = T.fillna(ayer)
    return out


def tipica(g, k):
    """La de siempre, guardada mientras se prueba la misma temporada."""
    if (g, k) not in Una.guardadas:
        Una.guardadas[g, k] = _tipica(g, k)
    return Una.guardadas[g, k]


def prevista(g, k):
    """mm de los k días siguientes: lo pronosticado ese día y, después de 15 días o si no hay pronóstico, lo típico."""
    t = pd.DataFrame({j: tipica(g, j) for j in range(1, min(k, 15) + 1)}).diff(axis=1)
    t[1] = tipica(g, 1)
    p = NADA["previstos"][g].iloc[:, :min(k, 15)].copy()
    p.columns = t.columns
    s = p.fillna(t).sum(axis=1)
    return s + tipica(g, k) - tipica(g, 15) if k > 15 else s


def cuentas(m, cuales, k, lluvia=C.cayo):
    """Al estimar (no al aprender), la lluvia medida de hoy y ayer todavía no salió: va la pronosticada anteayer o, si no hay, la típica."""
    X = _cuentas(m, cuales, k, lluvia)
    if lluvia is C.cayo:
        return X
    for c in cuales:
        t = c.split(":")
        if t[0] == "r" and t[2] == "0":
            s, g = C.LLUVIA[t[1]], t[1]
            falta = tipica(g, 2).shift(2) if g in CLIMA["con"] else None
            if falta is None:  # la cuenta de respaldo mira cada afluente: la parte que le toca de su grupo
                falta = s.groupby(s.index.month).transform("mean") * 2
            if lluvia is prevista and g in NADA["previstos"]:
                falta = NADA["previstos"][g].iloc[:, :2].sum(axis=1, min_count=2).shift(2).fillna(falta)
            X[c] = X[c] - s - s.shift(1) + falta
    return X


def cayo(g, k):  # la que cayó, para mostrar el techo; con la lluvia de hoy y ayer sin publicar
    return C.cayo(g, k)


LLUVIAS = {"typical": tipica, "forecast": prevista, "fallen": cayo}


def sin_ver(t):
    """Lluvia típica y alturas del medio, sin las temporadas t."""
    q = ~np.isin(C.ANIO, t)
    C.MEDIANAS = {c: round(float(C.H[c][q].median()), 2) for c in C.H}
    C.CLIMA = {k: pd.DataFrame({g: C.G[g][n & q].groupby(lambda d: d.month).mean() for g in C.G}).reindex(range(1, 13)) for k, n in (("con", C.NINO), ("sin", ~C.NINO))}
    for k in C.CLIMA:
        C.CLIMA[k] = C.CLIMA[k].fillna(CLIMA[k])


def estimar(m, cuales, dias, lluvias=("typical",), solo_antes_de=None):
    """{lluvia: caminos de 120 días} para los días pedidos (máscara). solo_antes_de: aprende solo de temporadas anteriores (B2)."""
    C.Ajuste, C.cuentas = Una, cuentas
    n = np.flatnonzero(dias)
    out = {q: np.full((len(n), len(M.DIAS)), np.nan) for q in lluvias}
    todas = np.unique(C.ANIO)
    for t in np.unique(C.ANIO[dias]):
        tapa = [x for x in todas if x >= solo_antes_de] if solo_antes_de else [t - 1, t, t + 1]
        Una.guardadas, Una.tapadas = {}, tuple(tapa)
        sin_ver(tapa)
        yo = dias & (C.ANIO == t)
        for q in lluvias:
            C.tipica = LLUVIAS[q]
            out[q][C.ANIO[n] == t] = M.caminos(m, cuales, yo)
    C.tipica, C.cuentas, C.Ajuste, C.MEDIANAS, C.CLIMA = _tipica, _cuentas, _Ajuste, MEDIANAS, CLIMA
    return out


def futuro_borrado(m, cuales, dia):
    """Prueba del futuro: borra todo lo posterior a 'dia' hasta el final de la temporada siguiente y vuelve a estimar. Tiene que dar lo mismo."""
    y = C.H.index
    dias = np.asarray(y == pd.Timestamp(dia))
    antes = estimar(m, cuales, dias, ("typical", "forecast"))
    t = C.ANIO[dias][0]
    q = (y > pd.Timestamp(dia)) & (C.ANIO <= t + 1)
    q &= y < pd.Timestamp(t + 1, 6, 30) - pd.Timedelta(days=120)  # los primeros días de la temporada siguiente a esa sí se usan para aprender, y miran 120 días atrás
    copia = {n: getattr(C, n) for n in ("H", "L", "G", "LLUVIA", "ONI")}
    for n in ("H", "L", "G", "LLUVIA"):
        z = getattr(C, n).copy()
        z.loc[q] = np.nan
        setattr(C, n, z)
    C.ONI = C.ONI.where(~q)
    ahora = estimar(m, cuales, dias, ("typical", "forecast"))
    for n, v in copia.items():
        setattr(C, n, v)
    assert all(np.isfinite(x).all() for x in (*antes.values(), *ahora.values()))
    return max(float(np.abs(antes[k] - ahora[k]).max()) for k in antes)


# ------------------------------------------------------------ medidas
def rangos(P, Y, h0, t, n, evac):
    """Lo que la página prometía (8 de cada 10), con márgenes de las otras temporadas y nunca más angosto que lo que ya erró en la misma crecida."""
    lo, hi = np.full_like(P, np.nan), np.full_like(P, np.nan)
    clase, E, lado = np.where(h0 >= evac, 0, np.where(h0 >= evac - 1, 1, 2)), Y - P, (1 - REGLAS["certeza"]["objetivo"]) / 2
    for j in range(3):
        for a in np.unique(t[clase == j]):
            yo, otros = (clase == j) & (t == a), (clase == j) & (abs(t - a) > 1)
            if len(np.unique(t[otros])) < REGLAS["certeza"]["temporadas_minimas"]:
                otros = (clase <= 1) & (abs(t - a) > 1)
            b, c = M.margenes(E[otros], t[otros], lado, 1 - lado)
            for i in np.flatnonzero(yo):
                x, z = (np.interp(M.DIAS, [0, *M.KS], v) for v in M.de_esta_crecida(E[yo], n[yo], n[i])) if j < 2 else (0, 0)
                lo[i], hi[i] = P[i] + np.minimum(b, x), P[i] + np.maximum(c, z)
    return lo, hi


def cm(x):
    return None if x is None or not np.isfinite(x) else round(100 * float(x))


def medir(P, Y, h0, rit, t, fechas, dentro=None, q=None):
    """Una fila por plazo. Cada temporada pesa igual. Un período suelto (menos de 370 días seguidos) es UN caso, aunque cruce el 1 de julio: ahí pesa igual cada día."""
    q = np.ones(len(h0), bool) if q is None else q
    if q.any() and (fechas[q][-1] - fechas[q][0]).days < 370:
        t = np.zeros(len(h0), int)
    out = {}
    for k in PLAZOS:
        y, p = Y[:, k - 1], P[:, k - 1]
        v = q & np.isfinite(y) & np.isfinite(p)
        if v.sum() < 5:
            continue
        T, media = t[v], lambda x: float(M.por_temporada(x, T).mean())  # noqa: B023, E731
        e, r = y[v] - p[v], {"same_as_today": abs(y - h0)[v], "same_pace": abs(y - h0 - rit * k)[v]}
        rival = min(r, key=lambda n: media(r[n]))
        a, b = M.por_temporada(abs(e), T), M.por_temporada(r[rival], T)
        mejor, gana = 1 - a.mean() / b.mean(), int((a < b).sum())
        mueve = abs(y - h0)[v] >= MIN_CAMBIO - 1e-9
        acierto = np.where(mueve, np.sign((p - h0)[v]) == np.sign((y - h0)[v]), np.nan)
        peor = int(np.argmax(abs(e)))
        out[str(k)] = {"days": int(v.sum()), "seasons": len(a), "error_cm": cm(a.mean()), "bias_cm": cm(-media(e)), "error_8_of_10_cm": cm(M.cuantiles(abs(e), T, (.8,))[0]),
                       "worst_cm": cm(-e[peor]), "worst_date": str(fechas[v][peor].date()), "same_as_today_cm": cm(media(r["same_as_today"])), "same_pace_cm": cm(media(r["same_pace"])),
                       "better_than_best_rival_pct": round(100 * mejor), "seasons_won": gana, "verdict": "wins" if mejor > 0 and gana >= 2 / 3 * len(a) else "loses" if mejor < 0 and gana < len(a) / 2 else "ties",
                       "in_range_pct": None if dentro is None else round(100 * media(dentro[v, k - 1])), "direction_pct": round(100 * media(acierto)) if mueve.sum() >= 5 else None, "direction_days": int(mueve.sum())}
    return out


def maximo(P, h0, fechas, y):
    """Qué fecha y altura del máximo decía 7 y 14 días antes. Solo crecidas terminadas."""
    real = y.idxmax()
    out = {"date": str(real.date()), "level_m": round(float(y.max()), 2)}
    for antes in (14, 7):
        i = np.flatnonzero(fechas == real - pd.Timedelta(days=antes))
        if len(i):
            p = np.r_[h0[i[0]], P[i[0], :30]]
            out[f"{antes}_days_before"] = {"said_date": str((fechas[i[0]] + pd.Timedelta(days=int(p.argmax()))).date()), "days_off": int(p.argmax()) - antes, "level_off_cm": cm(p.max() - y.max())}
    return out


# ------------------------------------------------------------ la primera versión, tal como estaba
def primera_version(carpeta, ciudad, dias):
    sys.path.insert(0, str(carpeta / "v1" / "scripts"))
    for n in ("motor", "bajada"):
        sys.modules.pop(n, None)
    mo, ba = importlib.import_module("motor"), importlib.import_module("bajada")
    cal, cre = (json.loads((carpeta / "v1" / "data" / f"{n}.json").read_text("utf-8")) for n in ("calibracion", "crecidas"))
    c = next(x for x in cal["cities"] if x["id"] == ciudad)
    f, mira = c["fall"], c["fall"]["like"] or ciudad
    curva, evac = mo.CurvaHQ(cal["hq_corrientes"]["table"]), {"itati": 7.5, "formosa": 8.3, "clorinda": 6.0}.get(ciudad, None if ciudad == "asuncion" else 7.0)
    ev, ix = ba.juntar(cre["rivers"], f["events"]), C.H.index
    q = json.loads((carpeta / "26605.json").read_text("utf-8"))
    andres = pd.Series({pd.Timestamp(o["timestart"][:10]): o["valor"] for o in q}, dtype=float).reindex(ix)
    fuente = {f"h_{x}": (C.A[x], 0) for x in CIUDADES} | {"q_yacyreta_out": (pd.Series(C.al["yacyreta_m3s"], ix, dtype=float), 1), "q_andresito": (andres, 1), "q_itaipu_out": (C._q["itaipu"].reindex(ix), 2)}
    n = np.flatnonzero(dias)
    P = np.full((len(n), len(M.DIAS)), np.nan)
    for j, i in enumerate(n):
        S = {k: {"points": [[ix[z].date().isoformat() + HORAS, float(s.iloc[z])] for z in range(i - 12, i - atraso + 1) if np.isfinite(s.iloc[z])]} for k, (s, atraso) in fuente.items()}
        corto = mo.estimar_7_dias(S, cal, curva) if mira == "corrientes" else mo.estimar_alturas(S, cal["forecast_level"][mira])
        h0 = C.A[ciudad].iloc[i]
        if not corto["points"] or not np.isfinite(h0):
            continue
        d = h0 - C.A[mira].iloc[i]
        pts = [{**p, **{k: p[k] + d for k in ("level_m", "low_m", "high_m")}} for p in corto["points"]]
        r = ba.proyectar(ix[i].date(), float(h0), pts, ev, evac, f["usual_m"], nino=bool(C.NINO.iloc[i]))["points"]
        for x in r[:len(M.DIAS)]:
            P[j, (pd.Timestamp(x["date"]) - ix[i]).days - 1] = x["level_m"]
    sys.path.pop(0)
    return P


# ------------------------------------------------------------ una ciudad
def una_ciudad(arg):
    ciudad, carpeta = arg
    NADA["previstos"] = previstos()
    base = "clorinda" if ciudad == "asuncion" else ciudad  # Asunción copia los cambios de Clorinda, como en la página
    m = C.MODELO[base]
    ix, y = C.H.index, C.A[ciudad]
    en = {p: np.asarray((ix >= a) & (ix <= b)) for p, (a, b) in PERIODOS.items()}
    alto = np.asarray(C.H[base] > m["evac_m"] - 1)
    cuales = W.opciones(m)[1 if m.get("caudales") else 0][1]
    con = W.con_caudales(m) if m.get("caudales") else cuales
    quiere = np.asarray(C.H[base] > m["evac_m"] - REGLAS["probado_desde_m_bajo_evacuacion"]) | np.any(list(en.values()), 0)
    quiere &= np.asarray(y.index >= y.first_valid_index() + pd.Timedelta(days=20))
    puertos = sorted({p for c in cuales for p in c.split(":")[1:3] if p in C.A} | {ciudad})
    lee = np.asarray(C.A[puertos].notna().all(axis=1))
    llena = np.asarray(C.completos(cuales))
    dias = quiere & lee & llena
    n = np.flatnonzero(dias)
    P = estimar(m, con, dias, tuple(LLUVIAS))
    respaldo = W.nombres(m, True)
    P["simplest"] = estimar(m, respaldo, dias)["typical"]
    h0, t, fechas = y.values[dias], C.ANIO[dias], ix[dias]
    if ciudad != base:
        P = {k: v + (h0 - C.H[base].values[dias])[:, None] for k, v in P.items()}
    Y = M.realidad(y, dias)
    rit = ((y - y.shift(3)) / 3).values[dias]
    rit = np.where(np.isfinite(rit), rit, 0)
    evac = m["evac_m"] if ciudad == base else m["evac_m"] - float((C.H[base] - C.H[ciudad])[alto].median())
    arriba, en = alto[dias], {p: v[dias] for p, v in en.items()}
    dentro = {}
    for k in ("typical", "forecast"):
        lo, hi = rangos(P[k], Y, h0, t, n, evac)
        dentro[k] = np.where(np.isfinite(Y), (Y >= lo - .005) & (Y <= hi + .005), np.nan)
    out = {"tested_days": int(dias.sum()), "not_tested": {p: int((np.asarray((ix >= a) & (ix <= b)) & ~dias & (ix <= y.last_valid_index())).sum()) for p, (a, b) in PERIODOS.items()}, "groups": {}}
    f = lambda k, q: medir(P[k], Y, h0, rit, t, fechas, dentro.get(k), q)  # noqa: E731
    grupos = {"all_high": arriba, "all_high_but_this": arriba & (t < ESTA), **en}
    for g, q in grupos.items():
        if q.any():
            out["groups"][g] = {k: f(k, q) for k in ("typical", "fallen", "simplest") + (("forecast",) if g in ("2015-16", "this_flood", "low_river_2026") else ())}
    out["phases"], out["peaks"] = {}, {}
    for g in CASOS:
        q = en[g]
        if q.sum() < 60:
            continue
        s = y[(ix >= PERIODOS[g][0]) & (ix <= PERIODOS[g][1])]
        falta = (fechas - s.idxmax()).days
        fases = {"rising": falta < -CERCA_DEL_MAXIMO, "peak": abs(falta) <= CERCA_DEL_MAXIMO, "falling": falta > CERCA_DEL_MAXIMO}
        out["phases"][g] = {n_: {k: {"error_cm": v["error_cm"], "bias_cm": v["bias_cm"], "best_rival_cm": min(v["same_as_today_cm"], v["same_pace_cm"]), "days": v["days"]} for k, v in f("typical", q & np.asarray(z)).items()} for n_, z in fases.items()}
        out["peaks"][g] = maximo(P["typical"], h0, fechas, s)
    q = en["this_flood"]  # el máximo todavía no se sabe: por el ritmo de los últimos 3 días
    out["phases"]["this_flood"] = {n_: {k: {"error_cm": v["error_cm"], "bias_cm": v["bias_cm"], "best_rival_cm": min(v["same_as_today_cm"], v["same_pace_cm"]), "days": v["days"]} for k, v in f("typical", q & z).items()} for n_, z in {"was_rising": rit * 3 > .05, "was_still": abs(rit * 3) <= .05, "was_falling": rit * 3 < -.05}.items()}
    if en["1998"].any():
        b2 = estimar(m, cuales, np.isin(np.arange(len(ix)), n[en["1998"]]), solo_antes_de=1997)["typical"]
        if ciudad != base:
            b2 += (h0 - C.H[base].values[dias])[en["1998"]][:, None]
        out["1998_learning_only_from_before"] = medir(b2, *(x[en["1998"]] for x in (Y, h0, rit, t)), fechas[en["1998"]])
    out["future_check_m"] = max(futuro_borrado(m, con, d) for d in ("1998-04-20", "2015-12-20", "2026-12-10") if dias[ix.get_loc(d)])
    if "rosario" in puertos:  # al costado: Rosario tuvo la escala corrida (correcciones_datos.json). La cuenta no se toca
        H = C.H
        C.H = H.copy()
        for c in C.leer("correcciones_datos.json")["scale"]:
            C.H.loc[c["from"]:c["to"], c["port"]] = np.nan
        q = np.asarray(C.completos(cuales))[dias] & (arriba | en["this_flood"])
        sin = np.full_like(P["typical"], np.nan)
        sin[q] = estimar(m, con, np.isin(np.arange(len(ix)), n[q]))["typical"]
        C.H = H
        if ciudad != base:
            sin += (h0 - C.H[base].values[dias])[:, None]
        out["without_shifted_rosario"] = {g: {k: {"now_cm": a["error_cm"], "without_cm": b["error_cm"], "days": a["days"], "seasons": a["seasons"]} for k, a, b in ((k, x, z[k]) for x, z in [(f("typical", q & v), medir(sin, Y, h0, rit, t, fechas, None, q & v))] for k, x in x.items())}
                                          for g, v in {"all_high": arriba, "1998": en["1998"], "this_flood": en["this_flood"]}.items() if (q & v).sum() >= 5}
    if carpeta:  # mismos días, misma lluvia (la típica: la primera versión no miraba lluvia) y mismos plazos
        q = (arriba | en["this_flood"]) & (fechas >= V1_DESDE)
        v1 = np.full_like(P["typical"], np.nan)
        v1[q] = primera_version(carpeta, ciudad, np.isin(np.arange(len(ix)), n[q]))
        nadie = np.isfinite(v1)
        hoy = np.where(nadie, P["typical"], np.nan)
        out["first_version"] = {"not_comparable": ["1982-83", "1992", "1998"], "groups": {}}
        for g, z in {"since_2006": q & (t < ESTA), "2015-16": q & en["2015-16"], "this_flood": q & en["this_flood"]}.items():
            a, b = medir(v1, Y, h0, rit, t, fechas, None, z), medir(hoy, Y, h0, rit, t, fechas, None, z)
            out["first_version"]["groups"][g] = {k: {"days": a[k]["days"], "seasons": a[k]["seasons"], "first_cm": a[k]["error_cm"], "now_cm": b[k]["error_cm"], "less_error_pct": round(100 * (1 - b[k]["error_cm"] / max(1, a[k]["error_cm"]))), "first_worst_cm": a[k]["worst_cm"], "now_worst_cm": b[k]["worst_cm"],
                                                       "first_direction_pct": a[k]["direction_pct"], "now_direction_pct": b[k]["direction_pct"]} for k in a}
    return ciudad, out


def main():
    carpeta = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    with ProcessPoolExecutor(4) as ex:
        rios = dict(ex.map(una_ciudad, [(c, carpeta) for c in CIUDADES]))
    sal = {"note": "Generado por scripts/medir_1998.py. Errores en cm, por plazo en días. bias: + dijo de más, - se quedó corta. typical: con la lluvia normal de la época (la que vale); forecast: con la que se pronosticó ese día; fallen: con la que cayó (techo). simplest: la cuenta de respaldo. "
                   "Puede ser algo optimista: los puertos y cortes se eligieron mirando también estas crecidas. La primera versión además había visto esos años.",
           "measured_to": str(C.A["corrientes"].last_valid_index().date()), "periods": PERIODOS, "cities": rios}
    (C.D / "prueba_1998.json").write_text(json.dumps(sal, ensure_ascii=False, separators=(",", ":")).replace('"tested_days"', '\n"tested_days"').replace('"groups"', '\n"groups"') + "\n", "utf-8")
    for c, r in rios.items():
        print(f"\n{c}: {r['tested_days']} días, sin probar {r['not_tested']}, futuro {r['future_check_m']:.1e}")
        for g, x in r["groups"].items():
            for k, z in x.items():
                print(f"  {g:18}{k:9}", *(f"{p}d {v['error_cm']}/{min(v['same_as_today_cm'], v['same_pace_cm'])}{ {'wins': '+', 'ties': '=', 'loses': '-'}[v['verdict']]} s{v['bias_cm']} r{v['in_range_pct']} d{v['direction_pct']} n{v['days']}|" for p, v in z.items()))
        print("  máximos", r["peaks"])
        print("  sin Rosario corrido", {g: {p: (v["now_cm"], v["without_cm"]) for p, v in z.items()} for g, z in r.get("without_shifted_rosario", {}).items()})
        for g, z in r.get("first_version", {}).get("groups", {}).items():
            print("  primera/hoy", g, {p: (v["first_cm"], v["now_cm"], v["days"]) for p, v in z.items()})


if __name__ == "__main__":
    main()
