#!/usr/bin/env python3
"""Mide el balance del Alto Paraná: de dónde viene el agua que entra a Itaipú, cuánto tarda, cuánto queda sin medir, cómo deducir un dato y cuánto se puede anticipar Itaipú.
Escribe data/alto_parana.json e imprime las tablas de docs/METODO.md. Usa numpy y data/*.json; no toca la red. Todo error es de temporadas que la cuenta no vio, sin las dos vecinas."""
import json
from datetime import date, timedelta

import numpy as np

import contraprueba as cp
from medir_contraprueba import Banco, col, corr, leer, linea, D

ALTO = 14000  # m³/s que traen los ríos medidos: desde ahí el agua se desparrama por el valle y tarda más
LAT = ("ivai", "piquiri", "sur")
VIAJES = {"arriba": range(1, 9), "ivai": range(0, 6), "piquiri": range(0, 4), "sur": range(0, 6)}
GRANDE = {"itaipu": 18000, "itaipu_in": 18000, "porto_primavera": 9000, "paranapanema": 3000, "ivai": 2000, "piquiri": 1500}
RIO_ARRIBA = ["porto_primavera:1", "porto_primavera:2", "porto_primavera:3", "porto_primavera:5", "paranapanema:1", "paranapanema:2", "paranapanema:3", "ivai:0", "ivai:1", "ivai:2", "piquiri:0", "piquiri:1", "sur:0", "sur:2"]
PUERTO = ["h_iguazu:0", "h_iguazu:0:2", "iguazu:0", "iguazu:1"]
DEDUCE = {
    "itaipu": {"Puerto Iguazú y ríos de arriba": [*PUERTO, *RIO_ARRIBA], "Puerto Iguazú": PUERTO, "ríos de arriba": RIO_ARRIBA},
    "itaipu_in": {"lo que salió y los ríos": ["itaipu:0", *RIO_ARRIBA], "lo que salió": ["itaipu:0", "itaipu:1"], "ríos de arriba": RIO_ARRIBA},
    "porto_primavera": {"el día anterior y lo que llegó a Itaipú": ["porto_primavera:1", "itaipu_in:-2", "itaipu_in:-3", "itaipu_in:-1", "paranapanema:0", "ivai:-1", "piquiri:-2", "sur:0"], "el día anterior y las tres represas de arriba": ["porto_primavera:1", "porto_primavera:2", "paranaiba:1", "grande:1", "tiete:1"],
                        "las tres represas de arriba": ["paranaiba:1", "grande:1", "tiete:1", "paranaiba:3", "grande:3", "tiete:3"]},
    "paranapanema": {"el día anterior": ["paranapanema:1", "paranapanema:2"]},
    "ivai": {"el día anterior y el Piquirí": ["ivai:1", "ivai:2", "piquiri:0", "piquiri:1"], "el Piquirí": ["piquiri:0", "piquiri:1", "piquiri:2"]},
    "piquiri": {"el día anterior y el Ivaí": ["piquiri:1", "piquiri:2", "ivai:0", "ivai:1"], "el Ivaí": ["ivai:0", "ivai:1"]},
}
TESTIGOS = {"itaipu": [RIO_ARRIBA, PUERTO], "porto_primavera": [["itaipu_in:-1", "itaipu_in:-2", "paranapanema:0", "ivai:-1", "piquiri:-2", "sur:0"], ["porto_primavera:1", "porto_primavera:2", "paranaiba:1", "grande:1", "tiete:1"]]}
RIOS = ("porto_primavera", "paranapanema", "ivai", "piquiri", "sur")
# Para adelantar Itaipú: cuánto traen hoy los ríos de arriba contra lo que está soltando, y si eso cambia. "brecha" = ríos - Itaipú; "hueco" = lo que entra - lo que sale
ADELANTE = ["brecha:0", "brecha:1", "brecha:2", "hueco:0", "rios:0", "rios:2"]
PIEZAS = {"rios": {k: 1 for k in RIOS}, "brecha": {**{k: 1 for k in RIOS}, "itaipu": -1}, "hueco": {"itaipu_in": 1, "itaipu": -1}}
r3 = lambda x: round(float(x), 3)  # noqa: E731


def nnls(A, b, vueltas=4000):
    """Mínimos cuadrados sin pesos negativos (gradiente acelerado)."""
    G, c = A.T @ A, A.T @ b
    paso, x = 1 / np.linalg.eigvalsh(G)[-1], np.maximum(0, np.linalg.lstsq(A, b, rcond=None)[0])
    y, t = x, 1.0
    for _ in range(vueltas):
        z = np.maximum(0, y - paso * (G @ y - c))
        t2 = (1 + (1 + 4 * t * t) ** .5) / 2
        y, x, t = z + (t - 1) / t2 * (z - x), z, t2
    return x


def datos():
    a, c = leer("alturas_historicas.json"), leer("caudales_historicos.json")
    ini, n = date.fromisoformat(c["from"]), len(c["flow"]["itaipu"])
    f = lambda v: np.array([np.nan if x is None else float(x) for x in v])  # noqa: E731
    X = {k: f(v) for k, v in c["flow"].items()}
    off = (ini - date.fromisoformat(a["from"])).days
    for k, v in (("h_iguazu", a["levels"]["iguazu"]), ("yacyreta", a["yacyreta_m3s"])):
        w = f(v)[off:off + n]
        X[k] = np.r_[w, np.full(n - len(w), np.nan)]
    X["sur"] = X["ivinhema"] + X["amambai"] + X["iguatemi"]
    X["arriba"] = X["porto_primavera"] + X["paranapanema"]
    for k, v in PIEZAS.items():
        X[k] = sum(a * X[q] for q, a in v.items())
    return [ini + timedelta(days=i) for i in range(n)], X


def viaje(X, sel):
    """Peso de cada día de atraso. Los pesos de cada río se llevan a sumar 1: lo que falta es agua sin medir, no agua inventada."""
    M = np.column_stack([corr(X[k], j) for k, ls in VIAJES.items() for j in ls])
    g = sel & ~np.isnan(M).any(1) & ~np.isnan(X["itaipu_in"])
    sd, out, i = M[g].std(0), {}, 0
    x = nnls(M[g] / sd, X["itaipu_in"][g]) / sd
    for k, ls in VIAJES.items():
        w = x[i:i + len(ls)]
        i += len(ls)
        w = np.where(w < .05 * w.sum(), 0, w)
        out[k] = {str(j): r3(p) for j, p in zip(ls, w / w.sum()) if p > 0}
    return out


def main():
    dias, X = datos()
    b = Banco(dias, X)
    y, conf = X["itaipu_in"], {}
    medido = sum(corr(X[k], 1) for k in ("arriba", *LAT))
    alto = medido >= ALTO
    dic = np.array([d >= date(2026, 12, 1) for d in dias])
    # ---- viajes y suma: los pesos también se ajustan sin ver la temporada
    conf["travel"] = {"high_from_m3s": ALTO, "low": viaje(X, ~alto), "high": viaje(X, alto)}
    print("viaje", json.dumps(conf["travel"]))
    llega = lambda k, v: np.where(alto, sum(p * corr(X[k], int(j)) for j, p in v["high"]["arriba" if k in ("porto_primavera", "paranapanema") else k].items()), sum(p * corr(X[k], int(j)) for j, p in v["low"]["arriba" if k in ("porto_primavera", "paranapanema") else k].items()))  # noqa: E731
    suma, resto = np.full(b.n, np.nan), np.full(b.n, np.nan)

    def ajuste(tr, v):
        """Lo que no se mide: crece con los ríos vecinos."""
        S = {k: llega(k, v) for k in ("porto_primavera", "paranapanema", *LAT)}
        falta = y - sum(S.values())
        out = {}
        for nm, s in (("low", ~alto), ("high", alto)):
            M = np.column_stack([S[k] for k in LAT] + [np.ones(b.n)])
            g = tr & s & ~np.isnan(M).any(1) & ~np.isnan(falta)
            sd = np.r_[M[g][:, :-1].std(0), 1]
            A = M[g] / sd
            P = np.eye(4) * g.sum() * .02
            P[-1, -1] = 0
            out[nm] = np.linalg.solve(A.T @ A + P, A.T @ falta[g]) / sd
        return S, M, out
    for z in sorted(set(b.temp)):
        tr, s = abs(b.temp - z) > 1, b.temp == z
        v = {"low": viaje(X, tr & ~alto), "high": viaje(X, tr & alto)}
        S, M, k = ajuste(tr, v)
        resto[s] = np.maximum(0, np.where(alto, M @ k["high"], M @ k["low"]))[s]
        suma[s] = (sum(S.values()) + resto)[s]
    S, M, k = ajuste(np.ones(b.n, bool), conf["travel"])
    conf["unmeasured"] = {nm: {"features": list(LAT), "coef": [r3(x) for x in k[nm][:-1]], "intercept": round(float(k[nm][-1]))} for nm in k}
    print("sin medir", conf["unmeasured"])
    rs = np.maximum(0, np.where(alto, M @ k["high"], M @ k["low"]))
    conf["error"] = {}
    for nm, s in (("todo", y > 0), ("menos de 10.000", y < 10000), ("10 a 15.000", (y >= 10000) & (y < 15000)), ("15 a 20.000", (y >= 15000) & (y < 20000)), ("20.000 o más", y >= 20000), ("diciembre 2026", dic)):
        s = s & ~np.isnan(suma + y)
        print(f" {nm}: {s.sum()} días, {len(set(b.temp[s]))} temporadas |", " ".join(f"{q} {100 * S[q][s].mean() / y[s].mean():.0f} %" for q in S), f"sin medir {100 * (y - sum(S.values()))[s].mean() / y[s].mean():.0f} % | suma contra entrada", linea(y, suma, s), "| sin sumar lo que no se mide", linea(y, sum(S.values()), s))
    for nm, s in (("low", ~alto), ("high", alto)):
        s = s & ~np.isnan(suma + y)
        e = abs(suma - y) / suma
        conf["error"][nm] = r3(np.percentile(e[s], 80))
        d = [e[s & (b.temp == z)] <= np.percentile(e[s & (abs(b.temp - z) > 1)], 80) for z in sorted(set(b.temp[s]))]
        print(f" margen {nm}: {100 * conf['error'][nm]:.1f} %; en temporadas no vistas acierta {100 * np.concatenate(d).mean():.0f} % ({s.sum()} días)")
    q = ~np.isnan(X["itaipu"] + y)
    print(" lo que sale menos lo que entra a Itaipú:", {nm: (round(float((X["itaipu"] - y)[s & q].mean())), round(float(abs(X["itaipu"] - y)[s & q].mean()))) for nm, s in (("todo", y > 0), ("20.000 o más", y >= 20000), ("diciembre 2026", dic))}, "(medio, medio sin signo)")

    # ---- adelantar Itaipú
    conf["ahead"] = {}
    solo = [f"{k}:{j}" for k in ("itaipu", "itaipu_in") for j in (0, 1, 2, 3)]
    grande = np.where(X["itaipu"] > 15000, 4., 1.)
    for h in (1, 3, 5, 7, 10, 14):
        dif = corr(X["itaipu"], -h) - X["itaipu"]
        mod, p = b.ajustar(dif, ADELANTE, y > 0, np.nan_to_num(grande, nan=1), 3e-3)
        _, p0 = b.ajustar(dif, solo, y > 0, np.nan_to_num(grande, nan=1), 3e-3)
        g = ~np.isnan(p + p0 + dif)
        cuadro = {}
        for c in (0, 12000, 18000, 22000):
            s = g & (X["itaipu"] > c)
            cuadro[f"más de {c}"] = {"días": int(s.sum()), "igual que hoy": round(abs(dif[s]).mean()), "solo Itaipú": round(abs(p0 - dif)[s].mean()), "con los ríos": round(abs(p - dif)[s].mean())}
        print(f" Itaipú dentro de {h} días:", cuadro)
        if h == 7:
            pr = X["itaipu"] + p
            e = abs(p - dif) / pr
            mg = {}
            for nm, s in (("low", ~alto), ("high", alto)):
                s = s & g
                mg[nm] = r3(np.percentile(e[s], 80))
                d = [e[s & (b.temp == z)] <= np.percentile(e[s & (abs(b.temp - z) > 1)], 80) for z in sorted(set(b.temp[s]))]
                print(f"   margen {nm}: {100 * mg[nm]:.1f} %; en temporadas no vistas acierta {100 * np.concatenate(d).mean():.0f} %")
            junto = {}  # la misma cuenta, escrita con las series que se publican
            for f, x in zip(ADELANTE, mod["coef"]):
                n, j = f.split(":")
                for k, a in PIEZAS[n].items():
                    junto[f"{k}:{j}"] = junto.get(f"{k}:{j}", 0) + a * x
            conf["ahead"] = {"days": h, "features": list(junto), "coef": [float(f"{x:.6g}") for x in junto.values()], "intercept": mod["intercept"], "margin_rel": mg}

    # ---- deducir
    conf["deduce"], tes = {}, {}
    peso = {q: np.nan_to_num(np.where(X[q] > c, 4., 1.), nan=1) for q, c in GRANDE.items()}
    for q, cu in DEDUCE.items():
        res = []
        for nm, F in cu.items():
            mod, p = b.ajustar(X[q], F, y > 0, peso[q])
            s = (X[q] > GRANDE[q]) & (p > 0)
            res.append({"name": nm, "features": F, **mod, "margin_rel": r3(np.nanpercentile((abs(p - X[q]) / p)[s], 80))})
            print(f"deducir {q}, {nm}:", linea(X[q], p, y > 0), f"| más de {GRANDE[q]}", linea(X[q], p, X[q] > GRANDE[q]), "| dic 2026", linea(X[q], p, dic), "margen", res[-1]["margin_rel"])
        print("   repetir ayer / hace 3 días:", *(linea(X[q], corr(X[q], j), X[q] > GRANDE[q]) for j in (1, 3)))
        conf["deduce"][q] = sorted(res, key=lambda x: x["margin_rel"])
    # ---- dudar
    conf["doubt"] = {}
    for q in DEDUCE:
        v = X[q][~np.isnan(X[q])]
        u = conf["doubt"][q] = {"min": round(float(v.min() * .6)), "max": round(float(v.max() * 1.3)), "witnesses": []}
        rr = []
        for F in TESTIGOS.get(q, []):
            mod, p = b.ajustar(X[q], F, y > 0, peso[q])
            e = np.where(p > 0, X[q] / p - 1, np.nan)
            u["witnesses"].append({"features": F, **mod, "limit_rel": round(float(np.nanpercentile(abs(e), 95)), 2), "limit_repeated_rel": round(float(np.nanpercentile(abs(e), 80)), 2)})
            rr.append(p)
        if rr:
            lim = [w["limit_rel"] for w in u["witnesses"]]
            def marca(z):
                r = [np.where(p > 0, z / p - 1, np.nan) for p in rr]  # noqa: B023
                return np.all([x > a for x, a in zip(r, lim)], 0) | np.all([x < -a for x, a in zip(r, lim)], 0)  # noqa: B023
            base = ~np.isnan(X[q] + sum(rr))
            crec = base & (X[q] > GRANDE[q])
            print(f"dudas {q}: cortes {lim}; falsas alarmas {100 * marca(X[q])[base].mean():.1f} % ({base.sum()} días), en crecida {100 * marca(X[q])[crec].mean():.1f} % ({crec.sum()})", {nm: f"{100 * marca(X[q] * a)[crec].mean():.0f} %" for nm, a in (("30 % menos", .7), ("30 % más", 1.3), ("15 % menos", .85), ("sin una cifra", .1))})
    conf |= {"repeated_days": 3, "check_days": 9, "report_days": 3}
    conf = {"note": "Generado por scripts/medir_alto_parana.py. Caudales en m³/s. Ver docs/METODO.md, «El Alto Paraná».", "measured_at": dias[-1].isoformat(), **conf}
    (D / "alto_parana.json").write_text(json.dumps(conf, ensure_ascii=False, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    with np.errstate(all="ignore"):
        main()
