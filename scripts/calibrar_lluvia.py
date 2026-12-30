#!/usr/bin/env python3
"""Calibra la cuenta de la altura futura con 1981-2026. Necesita numpy y pandas. Escribe data/modelo_lluvia.json.

Qué variables usa cada ciudad está en REGLAS.md ("modelo"). medir_certeza.py usa estas mismas funciones para probarla sin mirar cada temporada.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

import lluvia as W
import pasado
from reglas import REGLAS

D = Path(__file__).resolve().parent.parent / "data"
leer = lambda n: json.loads((D / n).read_text("utf-8"))  # noqa: E731
KS, MODELO, TOPE = REGLAS["dias_de_la_cuenta"], REGLAS["modelo"], REGLAS["tope_dato_raro"]
FUERZA = 300  # cuánto se frena a los coeficientes para que no se ajusten a la casualidad. Con 100 y 1000 el error casi no cambia
TOPE_ONI = 2.6  # el El Niño más fuerte con que se pudo calibrar

CORREGIDA = REGLAS["historia_corregida"]  # falso hasta el próximo reajuste: la cuenta de hoy aprendió con los originales
ll, al = leer("lluvia_historica.json"), pasado.alturas(CORREGIDA)
areas = {s["id"]: s["area_km2"] for r in leer("subcuencas.json")["rios"].values() for s in r}
A = pd.DataFrame(al["levels"], index=pd.date_range(al["from"], periods=len(al["levels"]["corrientes"])), dtype=float)  # tal como se midió
H = pd.DataFrame({c: A[c].interpolate(limit=REGLAS["hueco_maximo_dias"], limit_area="inside") for c in A})
_q = pasado.caudales(CORREGIDA)
_q = pd.DataFrame(_q["flow"], index=pd.date_range(_q["from"], periods=len(_q["flow"]["itaipu"])), dtype=float)
for _k, _v in W.CAUDALES.items():  # miles de m3/s, con el atraso con que se publican
    H[_k] = (_q[_v].sum(axis=1, skipna=False).interpolate(limit=REGLAS["hueco_maximo_dias"], limit_area="inside") / 1000).shift(REGLAS["atraso_caudales_dias"]).reindex(H.index)
L = pd.DataFrame(ll["rain"], index=pd.date_range(ll["from"], periods=len(ll["rain"]["iguazu"])), dtype=float).reindex(H.index)
G = pd.DataFrame({g: (L[i] * [areas[x] for x in i]).sum(axis=1, skipna=False) / sum(areas[x] for x in i) for g, i in W.GRUPOS.items()})
LLUVIA = pd.concat([G, L[[i for i in L if i not in G]]], axis=1)
MES = dict(zip("DJF JFM FMA MAM AMJ MJJ JJA JAS ASO SON OND NDJ".split(), range(1, 13)))
# El índice sale unos 50 días después del mes del medio de cada trimestre: la prueba usa solo el que ya se conocía
ONI = pd.Series({pd.Timestamp(y, MES[t], 15): a for t, y, a in leer("oni.json")["oni"]}).sort_index().resample("D").interpolate().shift(50, freq="D").reindex(H.index).ffill()
NINO = ONI >= REGLAS["el_nino"]["umbral_oni"]
ANIO = np.asarray(H.index.year + (H.index.month >= 7))  # temporada: de julio a junio
MEDIANAS = {c: round(float(H[c].median()), 2) for c in H}
CLIMA = {k: pd.DataFrame({g: G[g][q].groupby(lambda d: d.month).mean() for g in G}) for k, q in (("con", NINO), ("sin", ~NINO))}


def matriz(cuales):
    """Una columna por variable, con la misma receta que lluvia.rasgos()."""
    X, ac = {}, {}
    for c in cuales:
        t = c.split(":")
        if t[0] == "d":
            X[c] = H[t[1]].shift(int(t[2])) - H[t[1]].shift(int(t[3]))
        elif t[0] == "n":
            X[c] = H[t[1]] - MEDIANAS[t[1]]
        elif t[0] == "x":
            X[c] = (H[t[1]] - MEDIANAS[t[1]]) * (H[t[2]] - MEDIANAS[t[2]])
        elif t[0] == "r":
            s = ac.setdefault(t[1], LLUVIA[t[1]].cumsum().where(LLUVIA[t[1]].notna()))
            X[c] = s.shift(int(t[2])) - s.shift(int(t[3]))
        elif c == "oni":
            X[c] = ONI.clip(upper=TOPE_ONI)
        elif c == "cst":
            X[c] = 1.0
    return pd.DataFrame(X, index=H.index)


def completos(cuales):
    """Días con todos los datos de la cuenta. Los caudales pueden faltar (empiezan en 2000): esos días la página usa la cuenta sin ellos, y se mide igual."""
    return matriz([c for c in cuales if not c.startswith("f:") and not usa_caudal(c)]).notna().all(axis=1)


def usa_caudal(c):
    return any(q in W.CAUDALES for q in c.split(":"))


def cayo(g, k):
    """Lluvia que cayó de verdad en los k días siguientes: solo para ajustar."""
    s = G[g].cumsum().where(G[g].notna())
    return s.shift(-k) - s


def tipica(g, k):
    """Lluvia típica de los k días siguientes, según haya o no El Niño: es lo único que se sabe parado en ese día."""
    i = pd.date_range(H.index[0], periods=len(H) + max(KS) + 1)
    t = {q: (lambda s: s.shift(-k) - s)(pd.Series(CLIMA[q][g].reindex(i.month).values, index=i).cumsum()).reindex(H.index) for q in CLIMA}
    return t["con"].where(NINO, t["sin"])


def cuentas(m, cuales, k, lluvia=cayo):
    X = matriz([c for c in cuales if not c.startswith("f:")])
    return pd.concat([X, pd.DataFrame({c: lluvia(c[2:], k) for c in cuales if c.startswith("f:")})], axis=1)[cuales]


class Ajuste:
    """Regresión que se puede rehacer sin una temporada en milisegundos: guarda las sumas de cada temporada por separado."""

    def __init__(self, m, cuales, k, desde=None):
        """desde: aprende solo de los días a menos de tantos metros por debajo de evacuación."""
        y = H[m["propio"]]
        self.cols, V, d = cuales, cuentas(m, cuales, k), (y.shift(-k) - y).values
        self.j = cuales.index("cst")
        ok = (V.notna().all(axis=1) & np.isfinite(d) & (y > m["evac_m"] - (desde or REGLAS["probado_desde_m_bajo_evacuacion"]))).values
        w = np.where(y > m["evac_m"] - 1, 4, 1)  # los días de río alto pesan más
        V = V.values
        self.mu, self.sd = V[ok].mean(0), V[ok].std(0) + 1e-9  # solo para que las cuentas no pierdan precisión
        self.mu[self.j], self.sd[self.j] = 0, 1
        Z = np.c_[(V - self.mu) / self.sd, d]
        self.t = {a: (lambda z, p: ((z * p[:, None]).T @ z, z.T @ z, len(z)))(Z[q], w[q]) for a in np.unique(ANIO[ok]) for q in [ok & (ANIO == a)]}
        self.desde = int(H.index[ok][0].year)
        self.n = sum(x[2] for x in self.t.values())

    def sin(self, temporadas=()):
        """(media, desvío, coeficientes) sin esas temporadas."""
        q = [v for a, v in self.t.items() if a not in temporadas]
        W_, U, n, p = sum(x[0] for x in q), sum(x[1] for x in q), sum(x[2] for x in q), len(self.cols)
        m = U[self.j, :p] / n
        s = np.sqrt(np.maximum(np.diag(U)[:p] / n - m ** 2, 1e-9))
        m[self.j], s[self.j] = 0, 1
        T = np.diag(1 / s)
        T[self.j] -= m / s
        T[self.j, self.j] = 1
        P = FUERZA * np.eye(p)
        P[self.j, self.j] = 0
        b = np.linalg.solve(T.T @ W_[:p, :p] @ T + P, T.T @ W_[:p, p])
        return self.mu + m * self.sd, s * self.sd, b


def estimar(V, cols, ajuste, tope=TOPE):
    """Cambio de altura para cada fila de V, con el mismo tope que usa la página."""
    m, s, b = ajuste
    Z = (V - m) / s
    if tope:
        libre = np.array([W.sin_tope(c) for c in cols])
        Z = np.where(libre, Z, np.clip(Z, -tope, tope))
    return Z @ b


def factores():
    """Cuánto cambia la lluvia de 45 días contra la típica: bordes entre los que cayeron 6 de cada 10 períodos."""
    out = {}
    for q, cond in (("con", NINO), ("sin", ~NINO)):
        f = []
        for g in ("paraguay_medio", "pantanal", "andes", "parana_medio", "parana_alto"):
            e = pd.Series(CLIMA[q][g].reindex(H.index.month).values, index=H.index).rolling(45).sum()
            f.append((G[g].rolling(45).sum() / e)[cond].dropna().quantile([.2, .8]).values)
        out[q] = {"poca": round(float(np.mean([x[0] for x in f])), 2), "mucha": round(float(np.mean([x[1] for x in f])), 2)}
    return out


def ejemplo(m, cuales, hs, otra=None):
    """Un día alto de 2016 con la altura que da la cuenta en cada plazo: las pruebas lo rehacen sin numpy y tiene que dar lo mismo."""
    y = H[m["propio"]].where(matriz([c for c in cuales if not c.startswith("f:")]).notna().all(axis=1))
    dia = y.loc["2015-07":"2016-06"].idxmax()
    n = H.index.get_loc(dia)
    da = lambda c, k, a: estimar(cuentas(m, c, k, tipica).values[n:n + 1], c, a)[0]  # noqa: E731
    v = [da(cuales, k, a) if not otra or k not in otra else (da(cuales, k, a) + da(W.con_caudales(m), k, otra[k])) / 2 for k, a in hs.items()]
    return {"date": str(dia.date()), "oni": round(float(ONI.iloc[n]), 6), "nino": bool(NINO.iloc[n]), "change_m": [round(float(x), 4) for x in v]}


def main():
    r = lambda v, n: [round(float(x), n) for x in v]  # noqa: E731
    sal = {"nota": "Generado por scripts/calibrar_lluvia.py", "oni_max": TOPE_ONI, "medians": MEDIANAS, "scenario_factors": factores(),
           "climate_mm_day": {q: {g: r(c[g], 2) for g in c} for q, c in CLIMA.items()}, "rivers": {}}
    print("factores de lluvia:", sal["scenario_factors"])
    for ciudad, m in MODELO.items():
        sal["rivers"][ciudad] = {}
        alto = m.get("aprende_rio_alto_m")
        casos = [(n, c, None) for n, c in W.opciones(m) if n != "con_caudales"]
        for nombre, cuales, desde in casos + [(W.ALTO[n], c, alto) for n, c, _ in casos if alto and n in W.ALTO]:
            hs, crudo = {}, {}
            for k in KS:
                aj = Ajuste(m, cuales, k, desde)
                mu, sd, b = crudo[k] = aj.sin()
                hs[str(k)] = {"coef": r(b, 5), "mean": r(mu, 4), "sd": r(sd, 4)}
                if k == 7:
                    miro = {"days": aj.n, "seasons": len(aj.t), "from": aj.desde, "only_high": bool(desde)}
            sal["rivers"][ciudad][nombre] = {"features": cuales, "horizons": hs, "learned": miro, "example": ejemplo(m, cuales, crudo)}
            if nombre == "principal":
                base = crudo
        if m.get("caudales"):  # la principal, promediada en algunos plazos con la que además mira los caudales
            otra = {k: Ajuste(m, W.con_caudales(m), k).sin() for k in m["caudales"]}
            p = sal["rivers"][ciudad]["principal"]
            sal["rivers"][ciudad]["con_caudales"] = {**p, "features": W.con_caudales(m), "half": {str(k): {"coef": r(b, 5), "mean": r(mu, 4), "sd": r(sd, 4)} for k, (mu, sd, b) in otra.items()}, "example": ejemplo(m, W.nombres(m), base, otra)}
        print(ciudad, len(W.nombres(m)), "variables; respaldo", len(W.nombres(m, True)))
    (D / "modelo_lluvia.json").write_text(json.dumps(sal, ensure_ascii=False), "utf-8")


if __name__ == "__main__":
    main()
