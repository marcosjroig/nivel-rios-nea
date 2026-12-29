"""Afluentes, lluvia y El Niño: arma los datos que explican por qué el río sube o baja."""
from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta
from pathlib import Path

import lluvia as W
import motor as m
from reglas import REGLAS

D = Path(__file__).resolve().parent.parent / "data"
leer = lambda n: json.loads((D / n).read_text("utf-8"))  # noqa: E731
TRIM = {"DJF": "diciembre-febrero", "JFM": "enero-marzo", "FMA": "febrero-abril", "MAM": "marzo-mayo", "AMJ": "abril-junio", "MJJ": "mayo-julio", "JJA": "junio-agosto",
        "JAS": "julio-septiembre", "ASO": "agosto-octubre", "SON": "septiembre-noviembre", "OND": "octubre-diciembre", "NDJ": "noviembre-enero"}

CAUDALES = {"itaipu": "q_itaipu_out", "iguazu": "q_af_iguazu"}  # las dos represas que más mueven a Corrientes


class Cuenca:
    def __init__(self, ins, S, hoy: date):
        self.hoy, self.S = hoy, S
        self.sub, self.hist, self.modelo = leer("subcuencas.json")["rios"], leer("lluvia_historica.json"), leer("modelo_lluvia.json")
        self.areas = {s["id"]: s["area_km2"] for r in self.sub.values() for s in r}
        af = ins.get("lluvia_afluentes") or {"medida": {}, "prevista": {}}
        self.prevista_at, ini = af.get("prevista_at"), date.fromisoformat(self.hist["from"])
        self.pasado, self.futuro = {}, {}
        for i in self.areas:
            med = af["medida"].get(i) or {(ini + timedelta(days=k)).isoformat(): v for k, v in enumerate(self.hist["rain"][i]) if v is not None and k > len(self.hist["rain"][i]) - 140}
            self.pasado[i], self.futuro[i] = W.serie_afluente(med, af["prevista"].get(i), hoy)
        self.oni = leer("oni.json")["oni"]

    # -------------------------------------------------- tabla de afluentes
    def comparar(self, serie, historia, desde, hasta):
        return W.comparar_con_historia({"from": self.hist["from"], "rain": historia}, desde, hasta, serie)

    def grupo(self, g):
        """Lluvia de la temporada de un grupo de afluentes contra todos los años."""
        mes, dia = map(int, REGLAS["temporada_desde"].split("-"))
        desde = date(self.hoy.year if (self.hoy.month, self.hoy.day) >= (mes, dia) else self.hoy.year - 1, mes, dia)
        n = min(125, (self.hoy - desde).days + 1)
        desde = self.hoy - timedelta(days=n - 1)
        r = self.comparar(sum(W.media_areal(self.pasado, self.areas, g)[-n:]), W.media_areal(self.hist["rain"], self.areas, g), desde, self.hoy)
        f = W.media_areal(self.futuro, self.areas, g)[:7] if all(self.futuro[i] for i in W.GRUPOS[g]) else []
        d = self.comparar(sum(f), W.media_areal(self.hist["rain"], self.areas, g), self.hoy + timedelta(days=1), self.hoy + timedelta(days=len(f))) if f else None
        return {"from": desde.isoformat(), **r, "next": d and {"mm": d["mm"], "normal_mm": d["normal_mm"], "ratio": d["ratio"], "days": len(f)}}

    def tabla(self):
        c, out = REGLAS["aporte_afluente"], []
        for rio, subs in self.sub.items():
            for s in subs:
                i = s["id"]
                r = self.comparar(sum(x or 0 for x in self.pasado[i][-30:]), self.hist["rain"][i], self.hoy - timedelta(days=29), self.hoy)
                f = self.futuro[i][:7]
                p = self.comparar(sum(f), self.hist["rain"][i], self.hoy + timedelta(days=1), self.hoy + timedelta(days=len(f))) if f else None
                q = self.S.get("q_af_" + i)
                u = m.ultimo(q)
                d7 = m.delta(q, 168) if u else None
                if d7 is not None and u[1] > 0:  # manda la medición de caudal
                    aporte = "igual" if abs(d7) <= c["cambio_caudal"] * (u[1] - d7) else "más" if d7 > 0 else "menos"
                else:  # sin medición: lluvia por día de ahora contra la de antes
                    n = c["dias_recientes"]
                    ya = [x for x in self.pasado[i][-n:] if x is not None] + f
                    antes = [x or 0 for x in self.pasado[i][-n - c["dias_previos"]:-n]]
                    a = sum(antes) / len(antes)
                    k = (sum(ya) / len(ya) + 0.5) / (a + 0.5) if ya else None  # 0,5 mm evita dividir por casi nada en seca
                    aporte = None if k is None else "más" if k >= c["crece"] else "menos" if k <= c["afloja"] else "igual"
                out.append({"id": i, "name": s["name"], "river": rio, "area_km2": s["area_km2"], "last30": {k: r[k] for k in ("mm", "normal_mm", "ratio", "rank", "years")},
                            "next7": p and {**{k: p[k] for k in ("mm", "normal_mm", "ratio")}, "max5_mm": max((round(sum(f[j:j + 5])) for j in range(len(f) - 4)), default=None)}, "flow_m3s": u and round(u[1]), "flow_d7_m3s": d7 and round(d7),
                            "flow_at": u and u[0].isoformat(timespec="minutes"), "contribution": aporte})
        return out

    # -------------------------------------------------- El Niño
    def nino(self, crecidas):
        t, y, v = self.oni[-1]
        previos = sorted(((a, yy) for tt, yy, a in self.oni if tt == t and yy < y), reverse=True)
        from bajada import cuantil, dias_hasta
        out = {"active": v >= REGLAS["el_nino"]["umbral_oni"], "oni": v, "season": TRIM[t], "year": y, "rank": 1 + sum(a > v for a, _ in previos), "since": self.oni[0][1],
               "previous": [{"year": yy, "oni": a} for a, yy in previos[:3]], "days_1m": {}}
        for rio in ("corrientes", "clorinda"):
            for k, f in (("con", True), ("sin", False)):
                d = [dias_hasta(e["cm"], -100) for e in crecidas[rio]["events"] if e["nino"] == f and e["peak_m"] > crecidas[rio]["evac_m"]]
                out["days_1m"][f"{rio}_{k}"] = {"n": len(d), "median": round(cuantil(d, 0.5))}
        return out

    def comparacion(self, rio, evac):
        """Este año contra los otros: lluvia desde el 1 de octubre, altura el mismo día y qué hizo el río después."""
        al = leer("alturas_historicas.json")
        niv, ia, ir = al["levels"][rio], date.fromisoformat(al["from"]), date.fromisoformat(self.hist["from"])
        gr = {g: W.media_areal(self.hist["rain"], self.areas, g) for g in ("paraguay_medio", "parana_medio")}
        mes, dia = map(int, REGLAS["temporada_desde"].split("-"))
        y1 = self.hoy.year if (self.hoy.month, self.hoy.day) >= (mes, dia) else self.hoy.year - 1
        n = min(125, (self.hoy - date(y1, mes, dia)).days + 1)
        t = self.oni[-1][0]
        oni = {y: v for tt, y, v in self.oni if tt == t}
        corr = self.oni[-1][1] - self.hoy.year
        L = lambda d: niv[(d - ia).days] if 0 <= (d - ia).days < len(niv) else None  # noqa: E731
        filas = []
        for y in range(1981, self.hoy.year):
            try:
                d = self.hoy.replace(year=y)
            except ValueError:
                d = date(y, 2, 28)
            k, hoy = (d - ir).days, L(d)
            sig = [x for x in (L(d + timedelta(days=j)) for j in range(181)) if x is not None]
            if k - n + 1 < 0 or hoy is None or len(sig) < 150:
                continue
            baja1 = next((j for j in range(181) if (L(d + timedelta(days=j)) or 99) <= hoy - 1), None)
            fuera = next((j for j in range(181) if (L(d + timedelta(days=j)) or 99) <= evac), None)
            d30 = L(d + timedelta(days=30))
            filas.append({"year": y, "oni": oni.get(y + corr), "rain": {g: round(sum(s[k - n + 1:k + 1])) for g, s in gr.items()},
                          "rain_after90": {g: round(sum(s[k + 1:k + 91])) for g, s in gr.items()}, "level_m": hoy, "d30_cm": None if d30 is None else round((d30 - hoy) * 100),
                          "days_over": sum(x >= evac for x in sig), "max_after_m": max(sig),
                          "days_to_minus_1m": baja1, "days_to_evac": fuera})
        ahora = {"year": self.hoy.year, "oni": self.oni[-1][2], "level_m": (m.ultimo(self.S.get("h_" + rio)) or (0, None))[1],
                 "rain": {g: round(sum(W.media_areal(self.pasado, self.areas, g)[-n:])) for g in gr}}
        fuertes = sorted((f for f in filas if (f["oni"] or 0) >= REGLAS["el_nino"]["fuerte_oni"]), key=lambda f: -f["year"])
        sin = [f for f in filas if f["oni"] is not None and f["oni"] < REGLAS["el_nino"]["umbral_oni"]]
        prom = lambda xs: sum(xs) / len(xs) if xs else None  # noqa: E731
        resto = {"years": len(sin), "rain": {g: round(prom([f["rain"][g] for f in sin])) for g in gr}, "level_m": round(prom([f["level_m"] for f in sin]), 2),
                 "days_over": round(prom([f["days_over"] for f in sin]))}
        # Cuánto más alto estuvo el río por cada 100 mm más de lluvia en su cuenca, mirando todos los años
        g = "paraguay_medio" if rio == "clorinda" else "parana_medio"
        a, b = [f["rain"][g] for f in filas], [f["level_m"] for f in filas]
        ma, mb = prom(a), prom(b)
        sab, saa, sbb = sum((x - ma) * (z - mb) for x, z in zip(a, b)), sum((x - ma) ** 2 for x in a), sum((z - mb) ** 2 for z in b)
        parecido = None
        if ahora["level_m"] is not None and fuertes:
            parecido = min(fuertes, key=lambda f: sum(abs(f["rain"][q] - ahora["rain"][q]) for q in gr) / 100 + abs(f["level_m"] - ahora["level_m"]))["year"]
        return {"evac_m": evac, "now": ahora, "strong": fuertes, "without": resto, "closest": parecido,
                "slope": {"group": g, "cm_per_100mm": round(sab / saa * 1e4), "corr": round(sab / (saa * sbb) ** 0.5, 2), "years": len(filas)}}

    # -------------------------------------------------- efecto de la lluvia en la altura
    def sendas(self, rio, serie):
        """{poca, normal, mucha}: altura por día según cuánto llueva. None si falta algún dato."""
        mod = self.modelo["rivers"][rio]
        u = m.ultimo(serie)
        if not u:
            return None
        niv = [m.valor_en(serie, u[0] - timedelta(days=k), 13) for k in range(14, -1, -1)]
        otro = None
        if mod.get("other"):
            so = self.S.get("h_" + mod["other"])
            otro = [m.valor_en(so, u[0] - timedelta(days=k), 25) for k in range(7, -1, -1)] if so else [None]
            if None in otro:
                return None
        gr = {g: W.media_areal(self.pasado, self.areas, g) for g in mod["groups"]}
        if None in niv:
            return None
        x = W.rasgos(niv, gr, min(self.oni[-1][2], self.modelo["oni_max"]), mod["median_m"], otro, mod.get("other_median_m") or 0.0)
        prev = {g: (W.media_areal({i: self.futuro[i][:min(len(self.futuro[j]) for j in W.GRUPOS[g])] for i in W.GRUPOS[g]}, self.areas, g) if all(self.futuro[i] for i in W.GRUPOS[g]) else []) for g in gr}
        rx = [(x, mod)]
        if mod.get("models"):  # Corrientes: lluvia de cada afluente por un lado, caudales de las represas por otro
            rx, ms = [], mod["models"]
            if all(None not in self.pasado[i][-60:] for i in self.areas):
                rx.append((W.rasgos_afluentes(x, self.pasado), ms["afluentes"]))
            q = {k: self._caudal(v) for k, v in CAUDALES.items()}
            if None not in q.values():
                y = dict(x)
                for k, s in q.items():
                    y.update(W.rasgos_caudal(k, s, ms["caudales"]["flow_median"][k]))
                rx.append((y, ms["caudales"]))
            rx = rx or [(x, mod)]
        fac = {"poca": self.modelo["scenario_factors"]["seco"], "normal": 1.0, "mucha": self.modelo["scenario_factors"]["lluvioso"]}
        out, tope = {}, REGLAS["tope_dato_raro"][rio]
        for n, f in fac.items():
            ts = [W.trayectoria(u[1], a, b, lambda g, k, f=f: W.futura(prev[g], self.modelo["climate_nino_mm_day"][g], self.hoy, k, f), tope) for a, b in rx]
            out[n] = [sum(v) / len(v) for v in zip(*ts)]
        return out

    def _caudal(self, clave):
        """8 días de caudal en miles de m³/s, hasta ayer o hasta 3 días antes si la fuente se atrasó. None si falta."""
        for atraso in (1, 2, 3, 4):
            s = [m.valor_en(self.S.get(clave), datetime.combine(self.hoy - timedelta(days=atraso + k), time(), m.ART), 13) for k in range(7, -1, -1)] if self.S.get(clave) else [None]
            if None not in s:
                return [v / 1000 for v in s]
        return None


def sumar_lluvia(corto, senda):
    """Días 1 a 7: mezcla la cuenta de caudales con la de lluvia y afluentes, que pesa más cada día. El margen no se achica."""
    c = REGLAS["corto_plazo"]
    if not senda or not corto["points"]:
        return corto
    pts = []
    for k, p in enumerate(corto["points"], 1):
        w = c["peso_dia_3"] + (c["peso_dia_7"] - c["peso_dia_3"]) * min(1, max(0, (k - 3) / 4))
        d = w * (senda["normal"][k] - p["level_m"])
        pts.append({**p, **{q: round(p[q] + d, 2) for q in ("level_m", "low_m", "high_m")}})
    return {**corto, "points": m.fases(senda["normal"][0], pts)}


def peso_lluvia(rio, exceso):
    p = REGLAS["peso_lluvia"][rio]
    if "historia_maxima" in p:  # la historia recién ayuda cuando se acaba lo que se puede prever
        a, b = p["historia_desde_dia"], p["historia_hasta_dia"]
        return lambda d: 1 - p["historia_maxima"] * min(1.0, max(0.0, (d - a) / (b - a)))
    return min(1.0, max(0.0, (exceso - p["desde_exceso_m"]) / (p["hasta_exceso_m"] - p["desde_exceso_m"])))
