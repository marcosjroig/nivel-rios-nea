#!/usr/bin/env python3
"""Mide y ajusta la contraprueba. Escribe data/contraprueba.json e imprime las tablas de docs/METODO.md. Usa numpy; la página no lo necesita.

  python scripts/medir_contraprueba.py [carpeta]     carpeta: dónde guardar lo bajado del INA, para no pedirlo otra vez

Todo error se mide en temporadas (julio a junio) que la cuenta no vio, sin las dos vecinas.
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import contraprueba as cp  # noqa: E402

D = Path(__file__).resolve().parent.parent / "data"
leer = lambda n: json.loads((D / n).read_text("utf-8"))  # noqa: E731
# Caudales que el INA calcula o recibe. Solo para ajustar y controlar: la página no los pide
INA = {"q_corrientes": 26616, "q_formosa": 26654, "q_posadas": 26611, "andresito": 26605, "q_itati": 29588, "q_bermejo": 35887}
# En qué se fija cada cuenta para deducir un dato. Se prueban en orden: la de menos error primero
ARR = ["itaipu:0", "itaipu:1", "itaipu:2", "itaipu:3", "iguazu:1", "iguazu:2", "iguazu:3"]
DEDUCE = {
    "yacyreta": {"2 días después": ["itaipu:1", "itaipu:2", "iguazu:1", "iguazu:2", "h_itaibate:-1", "h_itaibate:-2", "h_itaibate:-1:2", "h_itaibate:-2:2", "h_itati:-2", "h_itati:-2:2"],
                 "el mismo día": ["itaipu:1", "itaipu:2", "iguazu:1", "iguazu:2", "h_itaibate:0", "h_itaibate:0:2", "h_itati:0", "h_itati:0:2"],
                 "solo Itatí": ["h_itati:-2", "h_itati:-2:2", "h_itati:-3", "h_itati:-3:2"],
                 "solo río arriba": ["itaipu:1", "itaipu:2", "iguazu:1", "iguazu:2"]},
    "itaipu": {"Puerto Iguazú y Yacyretá": ["h_iguazu:0", "h_iguazu:0:2", "iguazu:0", "iguazu:1", "yacyreta:-1", "yacyreta:-2"],
               "Puerto Iguazú": ["h_iguazu:0", "h_iguazu:0:2", "iguazu:0", "iguazu:1"],
               "Yacyretá": ["yacyreta:-1", "iguazu:0", "iguazu:1"]},
    "iguazu": {"Andresito": ["andresito:-1", "andresito:0"], "el mismo día": ["andresito:0"]},
}
TESTIGOS = {"yacyreta": [ARR, ["h_itaibate:0", "h_itaibate:0:2", "h_itati:0", "h_itati:0:2"]],
            "itaipu": [["h_iguazu:0", "h_iguazu:0:2", "iguazu:0", "iguazu:1"], ["yacyreta:-1", "iguazu:0", "iguazu:1"]],
            }  # al Iguazú le falta un segundo testigo: la altura de Puerto Iguazú sigue a Itaipú. Solo se ve si falta o es imposible
CORTE = 5.5  # m en Corrientes: desde acá el río cuenta como alto y el agua tarda más
CUANTIL = {"yacyreta": 95, "itaipu": 95}  # cada testigo, solo, discrepa así en 1 de cada 20 días; los dos juntos, mucho menos


# ---------------------------------------------------------------- datos
def datos(carpeta):
    import fuentes as fu
    a, c = leer("alturas_historicas.json"), leer("caudales_historicos.json")
    ini = date.fromisoformat(a["from"])
    n = len(a["levels"]["corrientes"])
    dias = [ini + timedelta(days=i) for i in range(n)]
    f = lambda v: np.array([np.nan if x is None else float(x) for x in v])  # noqa: E731
    X = {"h_" + k: f(v) for k, v in a["levels"].items()} | {"yacyreta": f(a["yacyreta_m3s"])}
    off = (date.fromisoformat(c["from"]) - ini).days
    for k in ("itaipu", "iguazu"):
        v = np.full(n, np.nan)
        w = f(c["flow"][k])[:n - off]
        v[off:off + len(w)] = w
        X[k] = v
    for k, sid in INA.items():
        p = Path(carpeta) / f"{sid}.json"
        if not p.exists():
            p.write_bytes(fu.bajar(f"{fu.A5}/obs/puntual/observaciones?series_id={sid}&timestart={ini}&timeend={dias[-1]}", timeout=180))
        q = {t[:10]: v for t, v in fu.parse_observaciones(json.loads(p.read_text("utf-8")), 1, 90000)}
        X[k] = f([q.get(d.isoformat()) for d in dias])
    return dias, X


def corr(x, k):
    k = int(k)
    if k == 0:
        return x
    r = np.full(len(x), np.nan)
    if k > 0:
        r[k:] = x[:-k]
    else:
        r[:k] = x[-k:]
    return r


def col(X, r):
    n, k, *p = r.split(":")
    v = corr(X[n], k)
    return v ** int(p[0]) if p else v


class Banco:
    def __init__(self, dias, X):
        self.X, self.dias = X, dias
        self.anio = np.array([d.year for d in dias])
        self.temp = np.array([d.year + (d.month >= 7) for d in dias])
        self.n = len(dias)

    def ajustar(self, y, F, sel, peso=None, lam=1e-3):
        """Regresión con penalización. Devuelve (cuenta con todos los años, estimación de cada día sin ver su temporada ni las vecinas)."""
        M = np.column_stack([col(self.X, r) if isinstance(r, str) else r for r in F] + [np.ones(self.n)])
        ok = ~np.isnan(M).any(1)
        g = ok & ~np.isnan(y) & sel
        sd = M[g].std(0)
        sd[-1] = 1
        w = np.ones(self.n) if peso is None else peso

        def resolver(t):
            A, W = M[t] / sd, w[t][:, None]
            R = np.eye(A.shape[1]) * W.sum() * lam
            R[-1, -1] = 0
            return np.linalg.solve(A.T @ (A * W) + R, A.T @ (y[t] * W[:, 0])) / sd
        p = np.full(self.n, np.nan)
        for z in sorted(set(self.temp[ok])):
            t = ok & (self.temp == z)
            p[t] = M[t] @ resolver(g & (abs(self.temp - z) > 1))
        k = resolver(g)
        return {"coef": [float(f"{x:.6g}") for x in k[:-1]], "intercept": float(f"{k[-1]:.6g}")}, p


def linea(y, p, s):
    t = s & ~np.isnan(y) & ~np.isnan(p)
    e = (p - y)[t]
    return {"dias": int(t.sum()), "error": round(abs(e).mean()), "sesgo": round(e.mean()), "p90": round(np.percentile(abs(e), 90)), "pct": round(float(100 * (abs(e) / y[t]).mean()), 1)} if t.sum() else None


def mediana_tabla(h, q, paso):
    s = ~np.isnan(h) & ~np.isnan(q)
    out = []
    for x in np.arange(np.floor(h[s].min()), h[s].max() + paso, paso):
        t = s & (abs(h - x) <= paso / 4)
        if t.sum() >= 1:
            out.append([round(float(x), 2), float(np.median(q[t]))])
    r = [out[0]]
    for x, y in out[1:]:
        if y > r[-1][1]:
            r.append([x, round(y)])
    return r


# ---------------------------------------------------------------- 1. tiempos de viaje
def viajes(b, q, iguazu="iguazu"):
    """Cuántos días tarda: con cambios diarios, qué parte del cambio de abajo (q) llega a cada atraso. Aparte, con el río bajo y alto en Corrientes.
    Los días que traen menos de una décima parte no se cuentan."""
    h, out = b.X["h_corrientes"], {}
    dif = lambda x: x - corr(x, 1)  # noqa: E731
    for alto, sel in (("low", h < CORTE), ("high", h >= CORTE)):
        for grupo, lag in ((("yacyreta",), range(1, 8)), (("itaipu", iguazu), range(2, 9))):
            M = np.column_stack([dif(corr(b.X[k], j)) for k in grupo for j in lag] + [np.ones(b.n)])
            y = dif(q)
            g = sel & ~np.isnan(M).any(1) & ~np.isnan(y)
            c = np.linalg.lstsq(M[g], y[g], rcond=None)[0][:-1].reshape(len(grupo), -1)
            for k, w in zip(grupo, c):
                w = np.clip(w, 0, None)
                w = np.where(w < .1 * w.sum(), 0, w)
                w = w / w.sum()
                out.setdefault(k, {})[alto] = {str(j): round(float(x), 3) for j, x in zip(lag, w) if x > 0}
    return out


def viajes_lluvia():
    """Cuántos días después de llover se mueve el río: cambio diario de altura contra la lluvia de cada uno de los 15 días anteriores (1981 en adelante).
    Cuentan los días con un tercio o más del efecto del día más fuerte. Si la región junta varias cuencas, va del primero al último."""
    import calibrar_lluvia as C
    REG = {"alto_parana": ["misiones"], "iguazu": ["iguazu"], "paraguay": ["norte_paraguay", "asuncion_central", "tebicuary"]}
    VAN = {"corrientes": ["ivai_piquiri", "iguazu", "misiones", "norte_paraguay", "asuncion_central", "tebicuary"], "paso_patria": ["ivai_piquiri", "iguazu", "misiones"],
           "itati": ["ivai_piquiri", "iguazu", "misiones"], "clorinda": ["norte_paraguay", "asuncion_central", "chaco"], "formosa": ["norte_paraguay", "asuncion_central", "chaco"]}
    n, hc, out = 16, C.H["corrientes"].values, {r: {} for r in REG}
    for c, gs in VAN.items():
        y = C.H[c].values
        dy = np.r_[np.nan, np.diff(y)]
        X = np.column_stack([np.r_[np.full(k, np.nan), C.LLUVIA[g].values[:len(y) - k]] for g in gs for k in range(n)] + [y, np.ones(len(y))])
        for nivel, s in (("low", hc < CORTE), ("high", hc >= CORTE)):
            ok = s & np.isfinite(X).all(1) & np.isfinite(dy)
            mu, sd = X[ok].mean(0), X[ok].std(0) + 1e-9
            mu[-1], sd[-1] = 0, 1
            Z, P = (X[ok] - mu) / sd, 300 * np.eye(X.shape[1])
            P[-1, -1] = 0
            for i in range(len(gs) * n - 1):  # días vecinos, efecto parecido
                if (i + 1) % n:
                    P[i:i + 2, i:i + 2] += 600 * np.array([[1, -1], [-1, 1]])
            b = (np.linalg.solve(Z.T @ Z + P, Z.T @ dy[ok]) / sd)[:-2].reshape(len(gs), n)
            for r, de in REG.items():
                k = [d for g, w in zip(gs, b) if g in de for d in range(n) if w[d] >= w.max() / 3]
                if k:
                    out[r].setdefault(c, {})[nivel] = [max(1, min(k)), max(k)]
    out["paraguay"]["asuncion"] = out["paraguay"]["clorinda"]  # está enfrente
    return out


def main():
    carpeta = sys.argv[1] if len(sys.argv) > 1 else "/tmp"
    dias, X = datos(carpeta)
    b = Banco(dias, X)
    h, qi, anio = X["h_corrientes"], X["q_corrientes"], b.anio
    conf = {}
    pm = lambda *a: print(*a, flush=True)  # noqa: E731

    # ---- viaje
    conf["travel"] = {**viajes(b, qi), "high_from_m": CORTE, "paraguay_days": [0, 5]}
    rango = lambda v: {k: {r: [int(min(w, key=int)), int(max(w, key=int))] for r, w in x.items()} for k, x in v.items()}  # noqa: E731
    conf["travel"]["days"] = {c: rango(viajes(b, y)) for c, y in (("corrientes", qi), ("paso_patria", X["h_paso_patria"]), ("itati", X["h_itati"]))}
    for c, v in conf["travel"]["days"].items():
        pm("días hasta", c, v)
    pm("control, el Iguazú medido en Andresito hasta corrientes", rango(viajes(b, qi, "andresito"))["andresito"])
    conf["travel"]["rain"] = viajes_lluvia()
    pm("días desde la lluvia", conf["travel"]["rain"])
    llega = lambda k: np.where(h >= CORTE, sum(w * corr(X[k], j) for j, w in conf["travel"][k]["high"].items()), sum(w * corr(X[k], j) for j, w in conf["travel"][k]["low"].items()))  # noqa: E731
    for k in ("yacyreta", "itaipu", "iguazu"):
        pm("viaje", k, conf["travel"][k])
    yl = llega("yacyreta")

    # ---- Paraguay: contra lo que falta para cerrar (Corrientes menos Yacyretá, con el río bajo 7 m) y contra el puesto de Puerto Bermejo
    ft = mediana_tabla(X["h_formosa"], X["q_formosa"], .5)
    qf = np.array([np.nan if np.isnan(x) else cp.tabla(x, ft) for x in X["h_formosa"]])
    alto = np.clip(h - 5, 0, None)
    y2 = np.concatenate([np.where(h < 7, qi - yl, np.nan), X["q_bermejo"]])
    M2 = np.column_stack([np.tile(qf, 2), np.tile(alto, 2), np.ones(2 * b.n)])
    g2 = ~np.isnan(y2) & ~np.isnan(M2).any(1)
    t2 = np.tile(b.temp, 2)
    w2 = np.repeat([1 / max(1, g2[:b.n].sum()), 1 / max(1, g2[b.n:].sum())], b.n) * len(g2)

    def res(t):
        W = w2[t][:, None]
        return np.linalg.solve(M2[t].T @ (M2[t] * W), M2[t].T @ (y2[t] * W[:, 0]))
    k = res(g2)
    gp = np.full(b.n, np.nan)
    for z in set(b.temp):
        s = b.temp == z
        gp[s] = M2[:b.n][s] @ res(g2 & (abs(t2 - z) > 1))
    conf["paraguay"] = {"formosa_table": ft, "a": round(k[0], 3), "b_high_parana": round(k[1]), "high_from_m": 5, "c": round(k[2])}
    pm("Paraguay = a·Q(Formosa) + b·(Corrientes sobre 5 m) + c:", k.round(2))
    hc = X["h_clorinda"]
    mod, gc = b.ajustar(gp, ["h_clorinda:0", "h_clorinda:0:2", "h_clorinda:2", "h_corrientes:0"], anio >= 2006)
    conf["paraguay"]["without_formosa"] = {"features": ["h_clorinda:0", "h_clorinda:0:2", "h_clorinda:2", "h_corrientes:0"], **mod}
    g = np.where(np.isnan(gp), gc, gp)
    for nm, s in (("bajo 5 m", h < 5), ("5 a 7 m", (h >= 5) & (h < 7)), ("7 m o más", h >= 7)):
        pm(" Paraguay contra Puerto Bermejo", nm, linea(X["q_bermejo"], gp, s), "| Clorinda sola:", linea(X["q_bermejo"], gc, s & (anio >= 1981)))
    e = (gp - X["q_bermejo"]) / gp
    sg = float(np.nanstd(e))
    # ---- Corrientes: hasta 6,5 m la curva del INA; más arriba, la suma de los ríos (Posadas antes de que hubiera represa)
    pt = mediana_tabla(X["h_posadas"][anio < 1994], X["q_posadas"][anio < 1994], .5)
    qp = np.where(anio < 1994, X["q_posadas"], np.nan)
    p0 = sum(w * corr(qp, int(j) + 1) for j, w in conf["travel"]["yacyreta"]["high"].items())
    par = np.where(np.isnan(yl), p0, yl)
    suma = par + g
    sube = np.clip(h - corr(h, 3), -.6, .6)
    pesos = lambda x0, x, an: np.clip(1 - abs(x - x0) / an, 0, None)  # noqa: E731
    nudos = [6.5, 7.0, 7.5, 8.0, 8.5, 9.0]

    def curva(tr):
        """Altura -> caudal y m³/s por cada metro que sube en 3 días. Cada temporada pesa igual."""
        ta, ri = [], []
        ina = mediana_tabla(h[tr], qi[tr], .5)
        for x in np.arange(1, 6.6, .5):
            ta.append([float(x), cp.tabla(x, ina)])
        for x in np.arange(1, 9.1, .5):
            s = tr & ~np.isnan(suma) & ~np.isnan(sube) & (abs(h - x) < .5)
            if s.sum() < 15:
                continue
            w = pesos(x, h[s], .5) / np.array([(b.temp[s] == z).sum() for z in b.temp[s]])
            A = np.column_stack([np.ones(s.sum()), sube[s], h[s] - x])
            c = np.linalg.solve(A.T @ (A * w[:, None]) + np.diag([0, .02 * w.sum(), .02 * w.sum()]), A.T @ (suma[s] * w))
            ri.append([float(x), max(0.0, c[1])])
            if x > 6.5:
                ta.append([float(x), c[0]])
        out = [ta[0]]
        for x, y in ta[1:]:
            out.append([x, max(y, out[-1][1] + 300)])
        return out, ri

    def aplicar(ta, ri, s):
        return np.array([cp.tabla(x, ta) + cp.tabla(x, ri) * d if not np.isnan(x + d) else np.nan for x, d in zip(h[s], sube[s])])
    ta, ri = curva(np.ones(b.n, bool))
    conf["corrientes"] = {"table": [[x, round(y)] for x, y in ta], "rise_m3s_per_m": [[x, round(y)] for x, y in ri], "rise_cap_m": .6}
    pm("curva Corrientes", conf["corrientes"])
    t = np.full(b.n, np.nan)
    for z in sorted(set(b.temp)):
        s = b.temp == z
        t[s] = aplicar(*curva(abs(b.temp - z) > 1), s)
    vieja = qi
    # ---- cuánto yerra cada medida
    sp = float(np.nanstd((par - corr(X["q_itati"], 1))[(anio >= 1995)] / par[(anio >= 1995)]))
    rel, stt = (suma - t) / t, []
    for x in (2, 3, 4, 5, 6, 7, 8, 9):
        s = (abs(h - x) < .5) & ~np.isnan(rel)
        tot = float(np.sqrt((rel[s] ** 2).mean()))
        otros = float(np.sqrt(np.nanmean(((sp / 1.41 * par[s]) ** 2 + (sg / 1.41 * g[s]) ** 2) / t[s] ** 2)))
        stt.append([x, round(max(.025, max(0, tot ** 2 - otros ** 2) ** .5), 3)])
        pm(f" altura {x} m: {s.sum()} días, {len(set(b.temp[s]))} temporadas. Suma de ríos menos altura: sesgo {np.mean((suma - t)[s]):.0f}, error {np.mean(abs(suma - t)[s]):.0f}; con la curva publicada: sesgo {np.nanmean((suma - vieja)[s]):.0f}, error {np.nanmean(abs(suma - vieja)[s]):.0f}")
    # Itatí y Puerto Bermejo también salen de una curva: la mitad de la diferencia (en varianza) es de ellos
    conf["error"] = {"parana_rel": round(sp / 1.41, 3), "paraguay_rel": round(sg / 1.41, 3), "corrientes_rel": stt, "itaipu_margin_rel": .05, "iguazu_margin_rel": .15, "open_from_sigmas": 1.5}
    pm("errores", conf["error"])
    i83 = dias.index(date(1983, 6, 23))
    pm("23/6/1983: altura", h[i83], "curva publicada", round(vieja[i83]), "nuestra sin ver 1983", round(t[i83]), "suma", round(suma[i83]), "| publicado en un trabajo: 58.000")

    # ---- deducir
    conf["deduce"], ded = {}, {}
    peso = {"yacyreta": np.where(X["yacyreta"] > 18000, 4., 1.), "itaipu": np.where(X["itaipu"] > 15000, 4., 1.), "iguazu": np.where(X["iguazu"] > 4000, 4., 1.)}
    corte = {"yacyreta": (20000, 28000), "itaipu": (18000, 24000), "iguazu": (4000, 8000)}
    esta = np.array([d >= date(2026, 10, 1) for d in dias])
    for q, cu in DEDUCE.items():
        conf["deduce"][q] = []
        y = X[q]
        for nm, F in cu.items():
            mod, p = b.ajustar(y, F, anio >= 2000, np.nan_to_num(peso[q], nan=1))
            ded[q, nm] = p
            s = (y > corte[q][0]) & (p > 0)
            conf["deduce"][q].append({"name": nm, "features": F, **mod, "margin_rel": round(float(np.nanpercentile((abs(p - y) / p)[s], 80)), 3)})
            pm(f"deducir {q}, {nm}:", {f"más de {c}": linea(y, p, (y > c) & (anio >= 2000)) for c in (0, *corte[q])} | {"esta crecida": linea(y, p, esta)}, "margen", conf["deduce"][q][-1]["margin_rel"])
        for d in (1, 3, 7):
            pm(f"  repetir el dato de hace {d} días:", {f"más de {c}": linea(y, corr(y, d), (y > c) & (anio >= 2000)) for c in corte[q]} | {"esta crecida": linea(y, corr(y, d), esta)})
    # al revés de verdad: Corrientes tres días después, menos el Paraguay
    inv = corr(t - g, -4)
    pm("deducir yacyreta, solo con Corrientes menos Paraguay:", {f"más de {c}": linea(X["yacyreta"], inv, (X["yacyreta"] > c) & (anio >= 2000)) for c in (0, 20000, 28000)} | {"esta crecida": linea(X["yacyreta"], inv, esta)})

    # ---- dudar
    conf["doubt"], tes = {}, {}
    for q, ws in TESTIGOS.items():
        y, L = X[q], []
        ps = []
        for F in ws:
            mod, p = b.ajustar(y, F, anio >= 2000, np.nan_to_num(peso[q], nan=1))
            r = np.where(p > 0, y / p - 1, np.nan)
            v = abs(r[anio >= 2000])
            L.append({"features": F, **mod, "limit_rel": round(float(np.nanpercentile(v, CUANTIL[q])), 2), "limit_repeated_rel": round(float(np.nanpercentile(v, 80)), 2)})
            ps.append(p)
        s = y[~np.isnan(y)]
        conf["doubt"][q] = {"min": round(float(s.min() * .6)), "max": round(float(s.max() * 1.3)), "witnesses": L}
        tes[q] = ps
        pm("testigos", q, [(w["limit_rel"], w["limit_repeated_rel"]) for w in L], conf["doubt"][q]["min"], conf["doubt"][q]["max"])
    s = X["iguazu"][~np.isnan(X["iguazu"])]
    conf["doubt"]["iguazu"] = {"min": round(float(s.min() * .6)), "max": round(float(s.max() * 1.3)), "witnesses": []}
    for q in ("yacyreta", "itaipu"):
        s = (anio >= 2000) & (h >= 5.5)
        pm(f"días sin dato publicado, {q}: {int(np.isnan(X[q])[anio >= 2000].sum())} de {int((anio >= 2000).sum())}; con Corrientes sobre 5,5 m: {int(np.isnan(X[q])[s].sum())} de {int(s.sum())}")
    conf |= {"repeated_days": 3, "check_days": 9, "report_days": 3, "change_days": 7}

    def marca(q, y):
        """Lo mismo que contraprueba.dudar, para toda la historia y con las cuentas que no vieron esa temporada."""
        u = conf["doubt"][q]
        r = [np.where(p > 0, y / p - 1, np.nan) for p in tes[q]]
        lim = [(w["limit_rel"], w["limit_repeated_rel"]) for w in u["witnesses"]]
        jun = lambda j: np.all([x > l[j] for x, l in zip(r, lim)], 0) | np.all([x < -l[j] for x, l in zip(r, lim)], 0)  # noqa: E731
        rep = np.all([y == corr(y, k) for k in range(1, conf["repeated_days"])], 0)
        return (y < u["min"]) | (y > u["max"]) | jun(0) | (rep & jun(1)), rep
    for q in TESTIGOS:
        y = X[q]
        base = ~np.isnan(y) & ~np.isnan(tes[q][0]) & ~np.isnan(tes[q][1]) & (anio >= 2000)
        crec = base & (y > corte[q][0])
        f0, rep = marca(q, y)
        pm(f"dudas {q}: falsas alarmas {100 * f0[base].mean():.2f} % de {base.sum()} días; en crecida {100 * f0[crec].mean():.2f} % de {crec.sum()}; esta crecida {f0[base & esta].sum()} de {(base & esta).sum()}; días con el número repetido {100 * rep[base].mean():.1f} %")
        rot = {"le falta una cifra (÷10)": y / 10, "30 % menos": y * .7, "30 % más": y * 1.3, "15 % menos": y * .85, "repite el de hace 3 días": corr(y, 3), "repite el de hace 5 días": corr(y, 5), "repite el de hace 7 días": corr(y, 7)}
        for nm, z in rot.items():
            m0, _ = marca(q, z)
            if nm.startswith("repite"):  # queda congelado: cuenta también como repetido
                u = [(w["limit_rel"], w["limit_repeated_rel"]) for w in conf["doubt"][q]["witnesses"]]
                r = [np.where(p > 0, z / p - 1, np.nan) for p in tes[q]]
                m0 = np.all([x > l[1] for x, l in zip(r, u)], 0) | np.all([x < -l[1] for x, l in zip(r, u)], 0)
                grande = crec & (abs(z / y - 1) > .2)
                pm(f"   roto, {nm}: lo ve {100 * m0[crec].mean():.0f} % en crecida; cuando el error pasa de 20 %, {100 * m0[grande].mean():.0f} % de {grande.sum()} días")
            else:
                pm(f"   roto, {nm}: lo ve {100 * m0[base].mean():.0f} % de los días, {100 * m0[crec].mean():.0f} % en crecida")

    # ---- el reparto entero, con el programa de la página, en temporadas no vistas para la curva y el Paraguay
    pm("reparto…")
    e = conf["error"]
    ste = np.array([np.nan if np.isnan(x) else cp.tabla(x, e["corrientes_rel"]) for x in h]) * t

    def cierre(p, spp):
        s1, s2, s3 = ste, spp * p, e["paraguay_rel"] * g
        S = s1 ** 2 + s2 ** 2 + s3 ** 2
        r = p + g - t
        an = np.maximum(1, abs(r) / (e["open_from_sigmas"] * S ** .5))
        return p - r * s2 ** 2 / S, g - r * s3 ** 2 / S, t + r * s1 ** 2 / S, an, abs(r) > e["open_from_sigmas"] * S ** .5
    P, G, T, an, no = cierre(yl, e["parana_rel"])
    pm("hoy, con cuentas que no vieron esta crecida:", {"altura": round(float(t[-1])), "Yacyretá": round(float(yl[-1])), "Paraguay": round(float(g[-1])), "total": round(float(T[-1]))})
    # Margen: lo que hubo que abrir para que 8 de cada 10 veces cayera dentro lo que dicen los puestos de Itatí y Puerto Bermejo, que esta cuenta no usa
    qt, qb = corr(X["q_itati"], 1), X["q_bermejo"]
    otros = {"total": (T, qt + qb), "parana": (P, qt), "paraguay": (G, qb)}
    mr, bien = {}, {}
    for k, (est, real) in otros.items():
        mr[k] = {}
        for nm, s in (("low", h < 5.5), ("high", h >= 5.5)):
            s = s & ~np.isnan(est) & ~np.isnan(real) & (anio >= 1995)
            x = abs(est - real) / est / an
            mr[k][nm] = round(float(np.percentile(x[s], 80)), 3)
            d = [x[s & (b.temp == z)] <= np.percentile(x[s & (abs(b.temp - z) > 1)], 80) for z in sorted(set(b.temp[s]))]
            pm(f" margen {k} {nm}: {100 * mr[k][nm]:.1f} % del valor; en temporadas no vistas acierta {100 * np.concatenate(d).mean():.0f} % ({s.sum()} días, {len(d)} temporadas); sesgo {np.mean((est - real)[s]):.0f}")
    e["margin_rel"] = mr
    dp = "2 días después"
    yd = np.where(h >= 5.5, sum(w * corr(ded["yacyreta", dp], j) for j, w in conf["travel"]["yacyreta"]["high"].items()), sum(w * corr(ded["yacyreta", dp], j) for j, w in conf["travel"]["yacyreta"]["low"].items()))
    P2, G2, T2, _, _ = cierre(yd, e["parana_rel"] * 1.3)
    mp2 = np.where(h >= 5.5, mr["parana"]["high"], mr["parana"]["low"]) * P2
    for nm, s in (("todo", h > 0), ("sobre 5,5 m", h >= 5.5), ("sobre 7 m", h >= 7)):
        s = s & (anio >= 1995)
        ok = lambda y, p, mm: round(100 * np.mean((abs(p - y) <= mm)[s & ~np.isnan(p) & ~np.isnan(y)]))  # noqa: E731
        pm(f" {nm}: no cierra {100 * no[s & ~np.isnan(P)].mean():.0f} % | Paraná contra Itatí", linea(qt, P, s), "| Paraguay contra Puerto Bermejo", linea(qb, G, s))
        pm(f"    escondiendo Yacyretá en todo el tramo: Paraná contra lo real (Yacyretá)", linea(yl, P2, s), ok(yl, P2, mp2), "% dentro del margen | total contra el que usa Yacyretá", linea(T, T2, s))
    dt, ds = t - corr(t, 7), suma - corr(suma, 7)
    for nm, s in (("todo", h > 0), ("sobre 5,5 m", h >= 5.5)):
        s = s & ~np.isnan(dt + ds) & (anio >= 1995)
        pm(f" cambio en 7 días, {nm}: {s.sum()} días, error {np.mean(abs(dt - ds)[s]):.0f}, cambio medio {np.mean(abs(dt)[s]):.0f}, 8 de cada 10 dentro de {100 * np.percentile((abs(dt - ds) / t)[s], 80):.1f} % del total")
    s = (h >= 5.5) & ~np.isnan(dt + ds) & (anio >= 1995)
    conf["error"]["change_margin_rel"] = round(float(np.percentile((abs(dt - ds) / t)[s], 80)), 3)
    conf = {"note": "Generado por scripts/medir_contraprueba.py. Caudales en m³/s, alturas en m de la escala de cada puerto. Ver docs/METODO.md, «La contraprueba».", "measured_at": dias[-1].isoformat(), **conf}
    (D / "contraprueba.json").write_text(json.dumps(conf, ensure_ascii=False, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    with np.errstate(all="ignore"):
        main()
