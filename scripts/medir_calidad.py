#!/usr/bin/env python3
"""Cuán confiables son los datos de base. Usa numpy y pandas; la página no los necesita.

  python scripts/medir_calidad.py [carpeta]     carpeta: dónde guardar lo bajado (INA, ANA, NOAA, NASA), para no pedirlo otra vez

Escribe tres archivos y no toca ningún dato histórico:
  data/calidad_datos.json       por fuente: error MEDIDO contra otra lectura, cobertura, último dato y problemas
  data/correcciones_datos.json  lo que está mal en las series guardadas, con su valor correcto o su evidencia
  data/completar.json           cómo deducir la última altura que falta (lo usa completar.py), medido en temporadas no vistas
"""
import json
import re
import sys
import time
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import fuentes as fu  # noqa: E402

D = Path(__file__).resolve().parent.parent / "data"
leer = lambda n: json.loads((D / n).read_text("utf-8"))  # noqa: E731
NOMBRE = {"corrientes": "Corrientes", "paso_patria": "Paso de la Patria", "itati": "Itatí", "itaibate": "Itá Ibaté", "posadas": "Posadas", "iguazu": "Puerto Iguazú", "clorinda": "Clorinda",
          "formosa": "Formosa", "asuncion": "Asunción", "concepcion": "Concepción", "rosario": "Rosario (Paraguay)"}
INA = {"corrientes": 26261, "clorinda": 26297, "formosa": 26299, "itati": 26259, "paso_patria": 26260, "itaibate": 26258, "iguazu": 26251, "posadas": 26256}
AUTOMATICAS = {"corrientes": 6764, "itati": 6711, "clorinda": 6950, "formosa": 6951}  # estaciones que miden solas, al lado de la escala
MARCA = {"corrientes": 7, "paso_patria": 7, "itati": 7.5, "clorinda": 6, "formosa": 8.3, "asuncion": 5.5, "concepcion": 6.5, "rosario": 6.5, "itaibate": 7}  # río alto: desde un metro menos. Las tres últimas de Paraguay y las de arriba no son marcas oficiales: solo separan días altos
# Con qué vecinos se deduce cada puerto, en orden de preferencia. Si falta uno se prueba la opción siguiente
VECINOS = {"corrientes": ("paso_patria", "itati"), "paso_patria": ("corrientes", "itati"), "itati": ("paso_patria", "itaibate", "corrientes"), "itaibate": ("itati", "paso_patria"), "clorinda": ("asuncion", "formosa"),
           "formosa": ("clorinda", "corrientes"), "asuncion": ("clorinda", "rosario"), "concepcion": ("rosario",), "rosario": ("concepcion", "asuncion")}
MAXIMO_CM, MAXIMO_DIAS, TEMPORADAS = 15, 7, 5  # no se completa si 8 de cada 10 veces no erra menos de 15 cm, ni después de 7 días, ni con menos de 5 temporadas de río alto
# Escala corrida: el puerto contra sus vecinos, con los días que tarda la onda. {vecino: atrasos}
CONTROL = {"rosario": {"concepcion": (1, 2, 3), "asuncion": (-2, -1, 0)}, "asuncion": {"clorinda": (-1, 0, 1), "concepcion": (3, 5)}, "clorinda": {"asuncion": (0, 1), "corrientes": (0,)},
           "corrientes": {"paso_patria": (0, 1), "itati": (0, 1)}, "paso_patria": {"corrientes": (0,), "itati": (0,)}, "itati": {"paso_patria": (0,), "itaibate": (0, 1)}, "itaibate": {"itati": (0, -1), "paso_patria": (0,)}}
# Revisado a mano, día por día, contra Concepción y Asunción. suma_m: lo que habría que sumar. None: la lectura no sirve
DUDOSOS = [("rosario", "1990-05-09", "1995-12-31", 1.0, "Marca un metro menos que lo que dicen los vecinos. El 1/1/1996 salta 1,01 m en un día, con Concepción y Asunción quietas. El comienzo es aproximado."),
           ("rosario", "2000-12-18", "2002-12-19", -1.0, "Marca cerca de un metro de más. Entre el 19 y el 22/12/2002 baja 1,51 m, con los vecinos quietos. El comienzo es aproximado."),
           ("rosario", "2011-02-19", "2011-08-31", None, "Marca unos dos metros menos que lo que dicen los vecinos. Del 25/8 al 1/9 sube 30 cm exactos por día, con Concepción quieta: parecen números puestos, no leídos."),
           ("rosario", "2011-12-06", "2012-04-06", None, "No acompaña a los vecinos: un metro de más, sin salto claro."),
           ("rosario", "2012-11-26", "2013-04-04", None, "No acompaña a los vecinos: un metro de más; sube 30 cm por día tres días seguidos.")]
PLUVIOMETROS = ["PA000086068", "PA000086134", "PA000086297", "PAM00086097", "PAM00086192", "PAM00086218", "PAM00086233", "PAM00086255", "PAM00086260"]
DIA = pd.Timedelta(days=1)


# ---------------------------------------------------------------- bajar y leer
def guardado(carpeta, nombre, url):
    p = Path(carpeta) / nombre
    if not p.exists():
        p.write_bytes(fu.bajar(url, timeout=180))
        time.sleep(1)
    return p.read_text("utf-8", "replace")


def serie_ina(carpeta, sid, desde="1981-01-01", lo=-5, hi=90000):
    js = json.loads(guardado(carpeta, f"calidad_{sid}.json", f"{fu.A5}/obs/puntual/observaciones?series_id={sid}&timestart={desde}&timeend={date.today()}"))
    return pd.Series({t: v for t, v in fu.parse_observaciones(js, lo, hi)}, dtype=float)


def diaria(s):
    s = s.groupby([t[:10] for t in s.index]).first()
    s.index = pd.to_datetime(s.index)
    return s


def historia():
    a = leer("alturas_historicas.json")
    ix = pd.date_range(a["from"], periods=len(a["levels"]["corrientes"]))
    return pd.DataFrame(a["levels"] | {"yacyreta": a["yacyreta_m3s"]}, index=ix, dtype=float)


def temporada(ix):
    return np.asarray(ix.year + (ix.month >= 7))


def corregir(H, cor):
    """Las series con las correcciones aplicadas, en memoria. Se puede repetir: lo ya corregido queda igual."""
    H = H.copy()
    for c in cor["dates"]:
        for p, v in c["values"].items():
            H.loc[pd.Timestamp(c["from"]):pd.Timestamp(c["to"]), p] = pd.Series(v, dtype=float).values
    for c in cor["scale"]:
        q = slice(c["from"], c["to"])
        H.loc[q, c["port"]] = np.nan  # para ajustar no se usan: ni siquiera sumando el metro
    return H


# ---------------------------------------------------------------- medidas
def error(e, unidad, contra, tipo, temporadas=None):
    e = pd.Series(e).dropna()
    a = e.abs()
    r = 0 if a.mean() >= 10 else 1
    f = lambda v: round(float(v), r) if r else round(float(v))  # noqa: E731
    return {"mean": f(a.mean()), "p80": f(a.quantile(.8)), "worst": f(a.max()), "bias": f(e.mean()), "unit": unidad, "against": contra, "kind": tipo, "days": len(e),
            "from": str(e.index.min().date()), "to": str(e.index.max().date()), **({"seasons": temporadas} if temporadas else {})}


def tramos_corridos(H, puerto, vecinos):
    """Tramos de 20 días o más en que un puerto se aparta de lo que dicen sus vecinos mucho más que siempre. No dice cuál de los dos está mal."""
    X = {f"{b}{k}{p}": H[b].shift(k) ** p for b, ks in vecinos.items() for k in ks for p in (1, 2)}
    X = pd.DataFrame(X).assign(c=1.0)
    ok = X.notna().all(axis=1) & H[puerto].notna()
    y, M = H[puerto][ok].values, X[ok].values
    w = np.ones(len(y))
    for _ in range(15):  # los tramos corridos no tienen que torcer la comparación
        e = y - M @ np.linalg.lstsq(M * w[:, None], y * w, rcond=None)[0]
        s = 1.48 * np.median(abs(e))
        w = np.sqrt(np.clip(1.5 * s / np.maximum(abs(e), 1e-9), 0, 1) * (abs(e) < 6 * s))
    m = pd.Series(e * 100, H.index[ok]).rolling(31, center=True, min_periods=15).median()
    mal = m.abs() > max(400 * s, 25)
    return round(100 * s, 1), [{"from": str(x.index[0].date()), "to": str(x.index[-1].date()), "cm": round(float(x.median()))} for _, x in m[mal].groupby((mal != mal.shift()).cumsum()[mal]) if len(x) >= 20]


def automatica(carpeta, puerto, H):
    """La escala que lee una persona a las 0 h contra la estación automática, a no más de 3 horas."""
    s = serie_ina(carpeta, AUTOMATICAS[puerto], "2019-01-01", -3, 15)
    s.index = pd.to_datetime([t[:16] for t in s.index])
    s = s[~s.index.duplicated()].sort_index()
    return ((s.reindex(H.index, method="nearest", tolerance=pd.Timedelta(hours=3)) - H[puerto]) * 100).dropna()


def cataratas(carpeta, anio, hasta):
    xml = ""
    for mes in range(1, 13):
        a = date(anio, mes, 1)
        b = date(anio + mes // 12, mes % 12 + 1, 1) - timedelta(days=1)
        if b < hasta or a <= hasta:
            b = min(b, hasta)
            xml += guardado(carpeta, f"cataratas_{a}_{b}.xml", f"{fu.ANA}?codEstacao=65992500&dataInicio={a:%d/%m/%Y}&dataFim={b:%d/%m/%Y}")
    p = fu.parse_ana(xml, 65992500, 50000, "9999")
    return pd.Series([v for _, v in p], pd.to_datetime([d for d, _ in p]), dtype=float)


def lluvia_contra_pluviometros(carpeta):
    """Suma de 3 y de 30 días: la NASA en el punto de cada pluviómetro de Paraguay (NOAA, GHCN-Daily). {3: tabla, 30: tabla} y cuántas estaciones sirvieron.
    Solo ventanas sin ningún día vacío. Los pluviómetros informan la mitad de los días, y más los de lluvia: comparar día por día hace parecer que la NASA queda corta."""
    out, usadas = {3: [], 30: []}, set()
    for e in PLUVIOMETROS:
        f = pd.read_csv(Path(carpeta) / f"{e}.csv") if (Path(carpeta) / f"{e}.csv").exists() else None
        if f is None:
            guardado(carpeta, f"{e}.csv", f"https://noaa-ghcn-pds.s3.amazonaws.com/csv/by_station/{e}.csv")
            f = pd.read_csv(Path(carpeta) / f"{e}.csv")
        f = f[(f.ELEMENT == "PRCP") & f.Q_FLAG.isna() & (f.DATE >= 19910101)]
        g = pd.Series(f.DATA_VALUE.values / 10, pd.to_datetime(f.DATE.astype(str)))
        if g.empty:
            continue
        nasa = json.loads(guardado(carpeta, f"{e}.nasa", _nasa(e, carpeta)))["properties"]["parameter"]["PRECTOTCORR"]
        n = pd.Series(nasa, dtype=float)
        n.index = pd.to_datetime(n.index)
        n = n[n >= 0]
        g = g.asfreq("D")
        for k in out:
            a, b = (x.rolling(k, min_periods=k).sum()[::k] if k == 3 else x.rolling(k, min_periods=k).sum() for x in (g, n.reindex(g.index)))
            q = pd.concat([a, b], axis=1).dropna()
            q = q[q.index.day == 1] if k == 30 else q
            out[k].append(q.set_axis(["g", "n"], axis=1))
            if k == 30 and len(q):
                usadas.add(e)
    return {k: pd.concat(v) for k, v in out.items()}, len(usadas)


def _nasa(estacion, carpeta):
    t = guardado(carpeta, "ghcnd-stations.txt", "https://noaa-ghcn-pds.s3.amazonaws.com/ghcnd-stations.txt")
    x = next(f for f in t.splitlines() if f.startswith(estacion)).split()
    return f"{fu.POWER}&latitude={x[1]}&longitude={x[2]}&start=19910101&end=20250831"


# ---------------------------------------------------------------- deducir la última altura
def rasgos(H, puerto, con, g):
    """Lo que cambió cada vecino en los g días sin lectura, y lo que venía cambiando el propio puerto hasta su último dato."""
    h = H[puerto]
    return np.column_stack([(H[v] - H[v].shift(g)).values for v in con] + [(h.shift(g) - h.shift(g + k)).values for k in (1, 3)] + [np.ones(len(H))])


def ajustar(M, y, w, T, sin=None):
    q = np.isfinite(M).all(1) & np.isfinite(y)
    if sin is not None:
        q &= abs(T - sin) > 1
    P = np.eye(M.shape[1])
    P[-1, -1] = 0
    A = M[q] * w[q][:, None]
    return np.linalg.solve(A.T @ M[q] + P, A.T @ y[q])


def medir_completar(H):
    """Para cada puerto, combinación de vecinos y cantidad de días: el error en temporadas que la cuenta no vio (ni las vecinas), como si faltaran las últimas lecturas."""
    T, sal, tabla = temporada(H.index), {}, {}
    esta = (T == T[-1]) & (H.index.month != 7) & (H.index.month != 8) & (H.index.month != 9)
    for p, vs in VECINOS.items():
        h = H[p]
        ops = [vs] + [(v,) for v in vs] if len(vs) > 1 else [vs]
        for con in ops:
            dias = {}
            for g in range(1, MAXIMO_DIAS + 1):
                b = h.shift(g)
                M, y, w = rasgos(H, p, con, g), (h - b).values, np.where(h >= MARCA[p] - 1, 4.0, 1.0)
                ok = np.isfinite(M).all(1) & np.isfinite(y)
                est = np.full(len(H), np.nan)
                for t in np.unique(T[ok]):
                    q = ok & (T == t)
                    est[q] = M[q] @ ajustar(M, y, w, T, t)
                e, alto = 100 * abs(y - est), (b >= MARCA[p] - 1).values & ok
                r = {"todo": ok, "alto": alto, "esta": ok & esta}
                medio = lambda v, q: float(pd.Series(v[q]).groupby(T[q]).mean().mean())  # noqa: E731
                m = max(np.quantile(e[q], .8) for q in r.values() if q.sum() >= 20)  # vale el peor de los tres
                n = len(np.unique(T[alto]))
                igual = 100 * abs(y)
                tabla[p, con, g] = {"igual": medio(igual, alto), "deducida": medio(e, alto), "esta_igual": medio(igual, r["esta"]), "esta": medio(e, r["esta"]), "p80": m, "temporadas": n}
                if m > MAXIMO_CM or n < TEMPORADAS or medio(e, alto) >= medio(igual, alto):
                    break  # si a g días no alcanza, a más días tampoco
                c = ajustar(M, y, w, T)
                dias[str(g)] = {"coef": [round(float(x), 4) for x in c[:-1]], "intercept": round(float(c[-1]), 4), "margin_cm": int(np.ceil(m)), "error_cm": round(medio(e, alto), 1), "repeat_cm": round(medio(igual, alto), 1), "seasons": n}
            if dias:
                sal.setdefault(p, []).append({"with": list(con), "days": dias})
    return sal, tabla


# ---------------------------------------------------------------- todo junto
def correcciones(H, carpeta):
    """Los días guardados un día antes de lo que corresponde: el INA fecha a las 0 h de acá, y en los horarios de verano eso caía en el día anterior."""
    crudas = {p: diaria(serie_ina(carpeta, s, lo=-3, hi=50)) for p, s in INA.items()} | {"yacyreta": diaria(serie_ina(carpeta, 26685, lo=0))}
    ver = pd.Series([(d + DIA / 2).tz_localize(fu.ARGENTINA).utcoffset() == timedelta(hours=-2) for d in H.index], H.index)
    out = []
    for _, x in ver[ver].groupby((ver != ver.shift()).cumsum()[ver]):
        a, b = x.index[0] - DIA, x.index[-1] + DIA
        ix, val = pd.date_range(a, b), {}
        for p, r in crudas.items():
            v = r.reindex(ix)
            v = v.where(v.notna(), H[p].reindex(ix).where(ix.isin([a, b])))  # los bordes que el INA no trae quedan como estaban
            if v.notna().any() and ((v - H[p].reindex(ix)).abs() > .005).any():
                val[p] = [None if np.isnan(z) else round(float(z), 2) for z in v]
        if val:
            out.append({"from": str(a.date()), "to": str(b.date()), "values": val})
    return out


def main():
    carpeta = sys.argv[1] if len(sys.argv) > 1 else "/tmp"
    H0, ins = historia(), leer("insumos.json")
    cor = {"note": "Generado por scripts/medir_calidad.py. Errores encontrados en las series guardadas. No se aplican solas: los archivos originales no se tocan. Ver docs/METODO.md, «Calidad de los datos».",
           "dates": correcciones(H0, carpeta),
           "scale": [{"port": p, "from": a, "to": b, "add_m": s, "evidence": t} for p, a, b, s, t in DUDOSOS],
           "restored": [{"port": "iguazu", "date": "2014-06-10", "value_m": 38.6, "evidence": "Se borró porque subió 10,1 m en un día y el límite es 10. Pero fue la crecida del Iguazú: el 9/6 marcó 28,5, el 11/6 marcó 36,1 y Salto Caxias soltó 21.304 m³/s el 8/6."}]}
    H = corregir(H0, cor)
    q = leer("caudales_historicos.json")
    Q = pd.DataFrame(q["flow"], index=pd.date_range(q["from"], periods=len(q["flow"]["itaipu"])), dtype=float)
    comp, tabla = medir_completar(H)
    for (p, con, g), r in tabla.items():
        print(f"{p:12} con {'+'.join(con):28} {g} días: repetir {r['igual']:5.1f} deducir {r['deducida']:5.1f} | esta crecida {r['esta_igual']:5.1f} {r['esta']:5.1f} | margen {r['p80']:4.1f} | {r['temporadas']} temporadas")

    ultimo = lambda k: (ins["series"].get(k) or {}).get("points", [[None]])[-1][0]  # noqa: E731
    desde = f"{temporada(H.index)[-1] - 1}-10-01"
    F = []

    def fuente(i, nombre, org, serie, e, texto, ult, cob_desde="2000-01-01", notas=()):
        s = serie[max(pd.Timestamp(cob_desde), serie.first_valid_index()):]
        F.append({"id": i, "name": nombre, "org": org, "error": e, "error_text": texto, "coverage_pct": round(100 * float(s.notna().mean()), 1), "coverage_from": str(s.index[0].date()), "last": ult and ult[:10], "problems": list(notas)})

    n = lambda v: str(v).replace(".", ",")  # noqa: E731
    escala = {p: tramos_corridos(corregir(H0, {**cor, "scale": []}), p, v) for p, v in CONTROL.items()}
    for p, (s, t) in escala.items():
        print("escala", p, "se aparta de los vecinos", s, "cm;", t)
    for p in NOMBRE:
        notas = [f"{t['from']} a {t['to']}: no coincide con los puertos vecinos por unos {abs(t['cm'])} cm. No se sabe cuál de ellos está mal." for t in escala.get(p, (0, []))[1] if not any(c["port"] == p and c["from"] <= t["to"] and t["from"] <= c["to"] for c in cor["scale"])]
        org = "DMH de Paraguay" if p in fu.DMH_PUERTOS else "INA, escala de Prefectura Naval"
        if p in AUTOMATICAS:
            x = automatica(carpeta, p, H.assign(**{p: diaria(serie_ina(carpeta, INA[p], lo=-3, hi=50)).reindex(H.index)}))
            e = error(x[desde:], "cm", "estación automática del INA al lado de la escala, a la misma hora", "segunda_lectura")
            print("automática", p, "por año (mediana, y desvío típico):", {int(y): (round(float(v.median())), round(float((v - v.median()).abs().median()), 1)) for y, v in x.groupby(x.index.year)})
            texto = f"Dos lecturas distintas, la de la persona y la del aparato, difieren {n(e['mean'])} cm en promedio en esta crecida. El peor día, {n(e['worst'])}."
        elif p == "posadas":
            r = {t[:10]: v for t, v in ins["respaldos"]["h_posadas"]["points"]}
            v = {t[:10]: v for t, v in ins["series"]["h_posadas"]["points"]} if ins["series"]["h_posadas"]["source"] != "dmh" else {}
            z = pd.Series({pd.Timestamp(t): 100 * (r[t] - v[t]) for t in sorted(r.keys() & v.keys())}, dtype=float)
            e = error(z, "cm", "lectura de Encarnación, enfrente (DMH de Paraguay)", "misma_lectura")
            texto = f"La de Encarnación, enfrente, es idéntica en {int((z.abs() < .5).sum())} de {len(z)} días: puede ser la misma lectura publicada dos veces. Sirve de respaldo, no prueba que esté bien."
        elif p == "iguazu":
            e, texto = None, "No hay otra lectura para comparar: el error no se pudo medir."
        else:
            con = VECINOS[p]
            M, y = rasgos(H, p, con, 1), (H[p] - H[p].shift(1)).values
            T, w = temporada(H.index), np.where(H[p] >= MARCA[p] - 1, 4.0, 1.0)
            z = pd.Series(100 * (y - M @ ajustar(M, y, w, T, T[-1])), H.index)[desde:]
            e = error(z, "cm", "lo que dicen los puertos vecinos para ese día: el error de lectura es menor que eso", "techo")
            texto = f"No hay otra lectura. Contra lo que dicen los puertos vecinos difiere {n(e['mean'])} cm en promedio en esta crecida: el error de lectura es menor."
        if p in INA:
            notas.append("En la historia guardada, los días de siete horarios de verano entre 1988 y 2009 están corridos un día.")
        notas += [f"{c['from'][:4]} a {c['to'][:4]}: escala o lectura mal. {c['evidence']}" for c in cor["scale"] if c["port"] == p]
        fuente("h_" + p, "Altura en " + NOMBRE[p], org, H0[p], e, texto, ultimo("h_" + p), notas=notas)

    # ---- caudales
    yac, andr = diaria(serie_ina(carpeta, 26685, lo=0)).asfreq("D"), diaria(serie_ina(carpeta, 26605, lo=0)).asfreq("D")
    it = diaria(serie_ina(carpeta, 29588, lo=0))
    x = pd.concat([it, yac.shift(2)], axis=1, keys=["a", "b"], sort=True).dropna()["2000":]
    x = x[x.b > 20000]
    e = error(100 * (x.a / x.b - 1), "%", "caudal calculado en Itatí dos días después, con más de 20.000 m³/s", "techo", len(set(temporada(x.index))))
    eby = ins["respaldos"].get("q_yacyreta_in", {}).get("compare") or {}
    fuente("q_yacyreta_out", "Agua que suelta Yacyretá", "EBY, publicada por el INA", yac, e,
           f"Contra lo que pasa por Itatí dos días después difiere {n(e['mean'])} % en promedio con el río crecido. Ahí entra también el error de la cuenta de Itatí.", ultimo("q_yacyreta_out"),
           notas=[f"Lo que entra, leído en el INA y en el sitio de la represa, difiere {n(eby.get('diff'))} % ({eby.get('days')} días). Es el mismo dato por dos caminos, no otra medición.", "El último día puede cambiar cuando el INA lo corrige: el 28/12/2026, 0,3 % en lo que sale y 2,6 % en lo que entra."])
    c = leer("contraprueba.json")
    itp = next(m for m in c["deduce"]["itaipu"] if m["name"] == "Puerto Iguazú")
    fuente("q_itaipu_out", "Agua que suelta Itaipú", "ONS de Brasil", Q["itaipu"],
           {"mean": None, "p80": round(100 * itp["margin_rel"], 1), "unit": "%", "against": "altura de Puerto Iguazú y caudal del Iguazú, con más de 18.000 m³/s (data/contraprueba.json)", "kind": "techo", "measured_at": c["measured_at"]},
           f"No hay otra medición. Contra la altura de Puerto Iguazú, 8 de cada 10 días difiere {n(round(100 * itp['margin_rel'], 1))} % o menos con el río crecido.", ultimo("q_itaipu_out"))
    cat = cataratas(carpeta, H.index[-1].year, H.index[-1].date())
    for i, nombre, org, s, k in (("q_andresito", "Caudal del Iguazú en Andresito", "INA", andr, 0), ("q_af_iguazu", "Agua que suelta Salto Caxias (Iguazú)", "ONS de Brasil", Q["iguazu"], 1)):
        e = error((100 * (s.shift(k) / cat - 1)).reindex(cat.index), "%", "caudal en las Cataratas (ANA de Brasil)" + (", un día después" if k else ", el mismo día"), "segunda_lectura" if not k else "techo")
        fuente(i, nombre, org, s, e, f"Contra lo medido en las Cataratas{' un día después' if k else ''} difiere {n(e['mean'])} % en promedio.", ultimo(i), notas=["Entre los dos lugares entra agua: parte de la diferencia es del río, no del dato."] if k else ["El caudal sale de la altura con una tabla: con el río muy alto erra más."])
    ap = leer("alto_parana.json")
    brasil = Q[["porto_primavera", "paranapanema", "ivai", "piquiri", "ivinhema", "amambai", "iguatemi"]].sum(axis=1, skipna=False)
    m = ap["error"]["high"]
    fuente("q_brasil", "Ríos que llegan a Itaipú", "ONS de Brasil", brasil, {"mean": None, "p80": round(100 * m, 1), "unit": "%", "against": "lo que Itaipú dice que entra", "kind": "techo"},
           f"La suma, contra lo que Itaipú dice que entra: 8 de cada 10 días difiere {n(round(100 * m, 1))} % o menos con el río crecido.", ultimo("q_af_porto_primavera"),
           notas=[f"Água Vermelha (río Grande) trae {int((Q['grande'] < 100).sum())} días con menos de 100 m³/s: la represa cerró o el dato está mal. No entra en ninguna cuenta de altura."])

    # ---- lluvia
    L = leer("lluvia_historica.json")
    R = pd.DataFrame(L["rain"], index=pd.date_range(L["from"], periods=len(L["rain"]["iguazu"])), dtype=float)
    ll, estaciones = lluvia_contra_pluviometros(carpeta)
    a, b = ll[30], ll[3]
    b = b[b.g + b.n >= 15]
    e = error(100 * (a.n - a.g) / a.g.mean(), "%", "pluviómetros de Paraguay, lluvia de 30 días", "segunda_lectura")
    e |= {"stations": estaciones, "days": len(a), "correlation_30d": round(float(a.corr().iloc[0, 1]), 2), "correlation_3d": round(float(ll[3].corr().iloc[0, 1]), 2), "error_3d_pct": round(100 * float((b.n - b.g).abs().sum() / b.g.sum()))}
    fuente("lluvia_medida", "Lluvia caída (satélite)", "NASA", R.min(axis=1, skipna=False), e, f"Contra pluviómetros de Paraguay, la lluvia de un mes difiere {n(e['mean'])} % en promedio, a veces de más y a veces de menos. En tres días seguidos con lluvia, {e['error_3d_pct']} %: sirve para semanas y zonas grandes, no para un día.",
           max((max(v) for v in ins["lluvia_afluentes"]["medida"].values()), default=None), "1981-01-01",
           ["Es un punto contra un cuadro de unos 50 km: en una cuenca entera la diferencia es menor.", "Alto Pilcomayo: el promedio cae de cerca de 1.850 a 650 mm por año desde fines de 1997, por un cambio de satélite.", "19/12/2026, centro de Paraguay: 236 mm contra unos 70 de los pluviómetros."])

    escribir = lambda f, o, s=None: (D / f).write_text(json.dumps(o, ensure_ascii=False, indent=s, separators=None if s else (",", ":")) + "\n", "utf-8")  # noqa: E731
    escribir("completar.json", {"note": "Generado por scripts/medir_calidad.py. Cómo deducir la última altura de un puerto con sus vecinos. margin_cm: 8 de cada 10 veces erró eso o menos, en el peor de tres grupos (todos los días, río alto, esta crecida). Ver docs/METODO.md, «Calidad de los datos».",
                                "measured_to": str(H.index[-1].date()), "max_margin_cm": MAXIMO_CM, "ports": comp}, 1)
    escribir("correcciones_datos.json", cor)
    escribir("calidad_datos.json", {"note": "Generado por scripts/medir_calidad.py. mean: diferencia media; p80: 8 de cada 10 días difiere eso o menos. kind: segunda_lectura = otra medición del mismo lugar; misma_lectura = parece el mismo dato publicado dos veces, no prueba nada; techo = comparación indirecta, el error del dato es menor. No existe un '% de confiabilidad' general: cada fuente tiene el suyo.",
                                    "measured_to": str(H.index[-1].date()), "sources": F}, 1)
    for f in F:
        print(f["id"], f["coverage_pct"], f["last"], f["error_text"])


if __name__ == "__main__":
    with np.errstate(all="ignore"):
        main()
