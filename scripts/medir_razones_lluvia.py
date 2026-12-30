#!/usr/bin/env python3
"""Las causas de lluvia de "Cómo llegamos a esta conclusión": escribe data/razones_lluvia.json. Necesita numpy y pandas.

  python scripts/medir_razones_lluvia.py           medio minuto, sin red
  python scripts/medir_razones_lluvia.py --bajar   además vuelve a bajar la lluvia de control (MERGE). Necesita eccodes; unos 5 minutos

1. "No llovería más de X mm en 7 días": X = previsto x times + plus_mm, para una chance de 80 o 90 %. Previsto: promedio de la NOAA y el modelo europeo.
   Se ajusta con las otras temporadas y se cuenta en la que quedó afuera si cayó X o menos, con X redondeado para arriba de 5 en 5, como se muestra.
2. Cuando se previó más (o menos) que lo normal, ¿llovió más (o menos) que lo normal? Y cuánto pasa sin mirar el pronóstico ("without").
Cada cosa se juzga con dos lluvias registradas: NASA POWER (MERRA-2, la de la página) y MERGE del CPTEC de Brasil (satélite y pluviómetros).
Se guarda en "others" y "this_flood" el número más bajo de las dos y, en "others", también el de octubre a marzo."""
import json
import sys

import numpy as np
import pandas as pd

import servicios_lluvia as S
import pasado
from reglas import REGLAS

D = S.DATA
ARCHIVO, CONTROL = D / "razones_lluvia.json", D / "lluvia_control.json"
MERGE = "https://ftp.cptec.inpe.br/modelos/tempo/MERGE/GPM/DAILY/{d:%Y}/{d:%m}/MERGE_CPTEC_{d:%Y%m%d}.grib2"
DIAS, CRECIDA = 7, "2026-" + REGLAS["temporada_desde"]
PARANA, PARAGUAY = ["corrientes", "paso_patria", "itati"], ["formosa", "clorinda", "asuncion"]
REGIONES = [
    ("lluvia_alto_parana", "el Alto Paraná", ["paranaiba", "grande", "tiete", "paranapanema", "ivai_piquiri"], PARANA),
    ("lluvia_iguazu_misiones", "el Iguazú y Misiones", ["iguazu", "misiones"], PARANA),
    ("lluvia_paraguay_arriba", "el Paraguay río arriba (Chaco, centro y norte de Paraguay)", ["norte_paraguay", "chaco", "asuncion_central"], PARAGUAY)]
C = REGLAS["vista"]["lluvia_3_dias_mm"]
FRANJAS = ((0, C["algo"]), (C["algo"], C["mucha"]), (C["mucha"], None))  # los cortes que ya usa la página: no se eligieron mirando el resultado
MAS, MENOS = REGLAS["lluvia_comparada"]["mucha"], REGLAS["lluvia_comparada"]["poca"]
PROBADAS = 4  # recta libre, los 60 días más parecidos, previsto más un número fijo, y esta: recta que nunca baja de lo previsto
AFLUENTES = {s["id"]: s for r in S.leer("subcuencas.json")["rios"].values() for s in r}


def bajar_control():
    import time
    import urllib.request
    from concurrent.futures import ThreadPoolExecutor

    import eccodes

    def uno(d):
        for n in range(4):
            try:
                m = eccodes.codes_new_from_message(urllib.request.urlopen(MERGE.format(d=d), timeout=60).read())
                g = lambda k: eccodes.codes_get(m, k)  # noqa: E731
                la0, lo0, paso, sube = g("latitudeOfFirstGridPointInDegrees"), g("longitudeOfFirstGridPointInDegrees"), g("iDirectionIncrementInDegrees"), g("jScansPositively")
                v = eccodes.codes_get_values(m).reshape(g("Nj"), g("Ni"))
                eccodes.codes_release(m)
                out = []
                for s in AFLUENTES.values():
                    x = []
                    for la, lo in s["points"]:  # medio grado alrededor de cada punto, como la grilla de la NASA y la NOAA
                        i, j = round(((la - la0) if sube else (la0 - la)) / paso), round(((lo - lo0) % 360) / paso)
                        w = v[i - 2:i + 3, j - 2:j + 3]
                        x.append(float(w[w < 9000].mean()))
                    out.append(round(sum(x) / len(x), 1))
                return out
            except Exception as e:
                error = e
                time.sleep(1 + 2 * n)
        print(d.date(), repr(error)[:80], flush=True)
        return [None] * len(AFLUENTES)
    dias = pd.date_range("2021-03-20", pd.Timestamp.today().normalize() - pd.Timedelta(days=2))
    with ThreadPoolExecutor(6) as ex:
        filas = list(ex.map(uno, dias))
    guardar_control(dias[0], {i: [f[k] for f in filas] for k, i in enumerate(AFLUENTES)})


def guardar_control(desde, lluvia):
    CONTROL.write_text(json.dumps({"nota": "Generado por scripts/medir_razones_lluvia.py --bajar. mm por día, promedio de los puntos de data/subcuencas.json. Cada fecha termina a las 9 de la mañana de Argentina. Solo para controlar: la página no la usa",
                                   "source": "CPTEC/INPE MERGE", "from": str(desde.date()), "rain": lluvia}, ensure_ascii=False, separators=(",", ":")) + "\n", "utf-8")


def region(zonas):
    """Por cada pronóstico viejo: p (previsto por el promedio), n (solo la NOAA), nasa y merge (lo que cayó en esos 7 días), c (lo normal)."""
    V, w = S.leer("pronosticos_viejos.json"), np.array([AFLUENTES[i]["area_km2"] for i in zonas], float)
    w /= w.sum()

    def cayo(archivo):
        h = pasado.lluvia() if archivo == "lluvia_historica.json" else S.leer(archivo)
        return (pd.DataFrame({i: pd.Series(h["rain"][i], pd.date_range(h["from"], periods=len(h["rain"][i])), dtype=float) for i in zonas}) * w).sum(axis=1, min_count=len(zonas))
    col = [V["zonas"].index("iguazu_afluente" if i == "iguazu" else i) for i in zonas]
    dijo = {k: pd.Series({pd.Timestamp(d): float(sum(a * (r[c][0] + r[c][1]) for a, c in zip(w, col))) for d, r in V[k].items()}) for k in ("noaa", "europeo")}
    F = pd.DataFrame({"n": dijo["noaa"], "e": dijo["europeo"]})
    F["p"] = (F.n + F.e) / 2
    y = cayo("lluvia_historica.json").rolling(DIAS, min_periods=DIAS).sum().shift(-DIAS)
    m = cayo("lluvia_control.json").rolling(DIAS, min_periods=DIAS).sum()
    base = y["1991":"2020"]
    normal = base.groupby(base.index.dayofyear).mean().rolling(31, center=True, min_periods=1).mean()
    F["nasa"] = y.reindex(F.index)
    F["merge"] = ((m.shift(-DIAS) + m.shift(-DIAS - 1)) / 2).reindex(F.index)  # su día va de 9 a 9: se promedian las dos semanas que rodean a la del pronóstico
    F["c"] = np.array(normal.reindex(np.minimum(F.index.dayofyear, 365)))
    F["t"], F["mes"] = F.index.year + (F.index.month >= 7), F.index.month
    return F.dropna(subset=["nasa", "merge"])


def recta(f, y, chance):
    """(times, plus_mm): la recta que deja abajo esa parte de los casos. Nunca menos que lo previsto: decir 'no más de 40' cuando se anuncian 45 confunde."""
    mejor = None
    for b in np.arange(20, 41) / 20:
        a = max(0.0, float(np.quantile(y - b * f, chance)))
        d = y - a - b * f
        e = float(np.where(d > 0, chance * d, (chance - 1) * d).mean())
        if mejor is None or e < mejor[0] - 1e-9:
            mejor = e, float(b), a
    return round(mejor[1], 2), round(mejor[2], 1)


def tope(f, times, plus):
    return np.ceil(np.round((np.asarray(f) * times + plus) / 5, 6)) * 5


def afuera(F, que, chance):
    """El X de cada día, con la recta de las otras temporadas."""
    x, t = np.empty(len(F)), F.t.values
    for z in set(t):
        q = t == z
        x[q] = tope(F[que].values[q], *recta(F[que].values[~q], F.nasa.values[~q], chance))
    return x


def parte(ok, t):
    return {"days": len(ok), "seasons": len(set(t)), "pct": int(100 * ok.mean() + 1e-9), "pct_seasons": int(100 * np.mean([ok[t == z].mean() for z in sorted(set(t))]) + 1e-9)}


def medir(F, q, bien):
    """bien(lluvia registrada) -> sí o no por día. Todo lo medido y, aparte, el más bajo."""
    esta, verano, t = np.asarray(F.index >= CRECIDA), np.asarray((F.mes >= 10) | (F.mes <= 3)), F.t.values
    todo, ahora = {}, {}
    for k in ("nasa", "merge"):
        ok = np.asarray(bien(F[k])).astype(float)
        for nombre, w in ((k, q & ~esta), (k + "_oct_mar", q & ~esta & verano)):
            if w.sum() >= 20:
                todo[nombre] = parte(ok[w], t[w])
        if (q & esta).sum() >= REGLAS["certeza"]["dias_minimos_esta_crecida"]:
            ahora[k] = parte(ok[q & esta], t[q & esta])
    peor = lambda d: min(d, key=lambda k: min(d[k]["pct"], d[k]["pct_seasons"])) if d else None  # noqa: E731
    a, b = peor(todo), peor(ahora)
    return {"others": todo.get(a), "this_flood": ahora.get(b), "worst": [a, b], "detail": {**todo, **{"this_flood_" + k: v for k, v in ahora.items()}}}


def con_y_sin(F, q, bien):
    """Lo medido con la condición y, en los mismos meses y contra la misma lluvia registrada, sin ella."""
    x, s = medir(F, q, bien), medir(F, np.ones(len(F), bool), bien)["detail"]
    a, b = x["worst"]
    return {**x, "without": {"others": s.get(a), "this_flood": s.get(f"this_flood_{b}")}}


def main():
    if "--bajar" in sys.argv:
        bajar_control()
    sal = {"note": "Generado por scripts/medir_razones_lluvia.py. No llovería más de: previsto x times + plus_mm, para arriba de 5 en 5. others y this_flood: el más bajo entre dos lluvias registradas (y octubre a marzo); detail: todos. "
                   "more y less: se previó más o menos que lo normal y así fue; without: cuánto pasa sin mirar el pronóstico, en los mismos meses y contra la misma lluvia", "forms_tried": PROBADAS, "source_forecast": ["noaa", "noruega"], "flood_from": CRECIDA, "regions": []}
    for i, nombre, zonas, ciudades in REGIONES:
        T = region(zonas)
        F, r = T.dropna(subset=["p"]), {"id": i, "name": nombre, "zones": zonas, "cities": ciudades, "days": DIAS}
        rel, siempre = F.p / F.c, np.ones(len(F), bool)
        r["bands"] = []
        X, B = {ch: afuera(F, "p", ch / 100) for ch in (90, 80)}, {ch: recta(F.p.values, F.nasa.values, ch / 100) for ch in (90, 80)}
        for a, b in FRANJAS:
            q = np.asarray((F.p >= a) & (F.p < (b or 1e9)))
            de = lambda ch: {"aim_pct": ch, "times": B[ch][0], "plus_mm": B[ch][1], "cuts_tried": PROBADAS, **medir(F, q, lambda y: y.values <= X[ch])}  # noqa: B023, E731
            r["bands"].append({"from_mm": a, "to_mm": b or float(np.floor(F.p.max())), **de(90), "aim_80": de(80)})
        XN = {ch: afuera(T, "n", ch / 100) for ch in (90, 80)}
        r["all"] = {str(ch): medir(F, siempre, lambda y: y.values <= X[ch]) for ch in X}  # noqa: B023
        r["noaa_alone"] = {str(ch): medir(T, np.ones(len(T), bool), lambda y: y.values <= XN[ch]) for ch in XN}  # noqa: B023
        r["more"] = {"when_ratio": MAS, **con_y_sin(F, np.asarray(rel >= MAS), lambda y: y > F.c)}  # noqa: B023
        r["less"] = {"when_ratio": MENOS, **con_y_sin(F, np.asarray(rel <= MENOS), lambda y: y < F.c)}  # noqa: B023
        e = F[F.index >= CRECIDA]
        tot = lambda x, a, b: round(float(x[a].sum() / x[b].sum()), 2)  # noqa: E731
        r["bias"] = {"forecast_over_nasa": tot(F, "p", "nasa"), "forecast_over_merge": tot(F, "p", "merge"), "nasa_over_merge": tot(T, "nasa", "merge"), "nasa_over_merge_this_flood": tot(e, "nasa", "merge")}
        sal["regions"].append(r)
        sal["from"], sal["to"] = str(F.index[0].date()), str(F.index[-1].date())
    ARCHIVO.write_text(json.dumps(sal, ensure_ascii=False, indent=1) + "\n", "utf-8")
    for r in sal["regions"]:
        print(r["name"], r["bias"])
        for b in r["bands"]:
            for x in (b, b["aim_80"]):
                print(f"  {b['from_mm']}-{b['to_mm']} mm, {x['aim_pct']} %: x {x['times']} + {x['plus_mm']}", x["others"], "esta", x["this_flood"])
        for k in ("more", "less"):
            print(" ", k, r[k]["others"], "esta", r[k]["this_flood"], "| sin mirar", r[k]["without"]["others"], r[k]["without"]["this_flood"])
        for ch in ("90", "80"):
            print("  todos", ch, r["all"][ch]["others"], r["all"][ch]["this_flood"], "| solo NOAA", r["noaa_alone"][ch]["others"], r["noaa_alone"][ch]["this_flood"])


if __name__ == "__main__":
    main()
