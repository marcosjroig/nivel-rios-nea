"""Afluentes, lluvia y El Niño: arma los datos que explican por qué el río sube o baja."""
from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import completar
import lluvia as W
import motor as m
import pasado
from reglas import REGLAS

D = Path(__file__).resolve().parent.parent / "data"
leer = lambda n: json.loads((D / n).read_text("utf-8"))  # noqa: E731
TRIM = {"DJF": "diciembre-febrero", "JFM": "enero-marzo", "FMA": "febrero-abril", "MAM": "marzo-mayo", "AMJ": "abril-junio", "MJJ": "mayo-julio", "JJA": "junio-agosto",
        "JAS": "julio-septiembre", "ASO": "agosto-octubre", "SON": "septiembre-noviembre", "OND": "octubre-diciembre", "NDJ": "noviembre-enero"}
PUERTOS = {"itaibate": "Itá Ibaté", "itati": "Itatí", "paso_patria": "Paso de la Patria", "iguazu": "Puerto Iguazú", "corrientes": "Corrientes", "clorinda": "Clorinda", "formosa": "Formosa",
           "asuncion": "Asunción", "concepcion": "Concepción", "rosario": "Rosario (Paraguay)"}


def misma_lluvia(base):
    """La lluvia prevista a 7 días que se muestra es siempre la de rain_check (promedio de la NOAA y MET Noruega, desde mañana): si no, la misma semana saldría con dos números.
    La cuenta de la altura no cambia. Si faltan los servicios, queda la de Open-Meteo."""
    zonas, mm = (base.get("rain_check") or {}).get("zones", {}), {}
    for t in base["tributaries"]:
        z = (zonas.get("iguazu_afluente" if t["id"] == "iguazu" else t["id"]) or {}).get("7")
        if t["next7"] and z and z["best_mm"] is not None and set(z["best_by"]) != {"open_meteo"}:
            n = t["next7"]
            mm[t["id"]] = (z["best_mm"], t["area_km2"])
            n["mm"], n["ratio"] = z["best_mm"], round(z["best_mm"] / n["normal_mm"], 2) if n["normal_mm"] else n["ratio"]
            n["max5_mm"] = n["max5_mm"] if n["max5_mm"] is None else min(n["max5_mm"], z["best_mm"])
    for g, x in base["groups"].items():
        n, ids = x["next"], W.GRUPOS[g]
        if n and n["days"] == 7 and all(i in mm for i in ids):
            n["mm"] = round(sum(mm[i][0] * mm[i][1] for i in ids) / sum(mm[i][1] for i in ids))
            n["ratio"] = round(n["mm"] / n["normal_mm"], 2) if n["normal_mm"] else n["ratio"]


class Cuenca:
    def __init__(self, ins, S, hoy: date):
        self.hoy, self.S = hoy, S
        self.sub, self.hist, self.modelo = leer("subcuencas.json")["rios"], pasado.lluvia(REGLAS["historia_corregida"]), leer("modelo_lluvia.json")
        self.areas = {s["id"]: s["area_km2"] for r in self.sub.values() for s in r}
        self.af = af = ins.get("lluvia_afluentes") or {"medida": {}, "prevista": {}}
        self.prevista_at, ini = af.get("prevista_at"), date.fromisoformat(self.hist["from"])
        self.pasado, self.futuro = {}, {}
        for i in self.areas:
            med = af["medida"].get(i) or {(ini + timedelta(days=k)).isoformat(): v for k, v in enumerate(self.hist["rain"][i]) if v is not None and k > len(self.hist["rain"][i]) - 140}
            self.pasado[i], self.futuro[i] = W.serie_afluente(med, af["prevista"].get(i), hoy)
        self.oni = leer("oni.json")["oni"]
        # Para sumar lo que cayó: un día sin dato cuenta como un día típico, nunca como 0 mm
        self.lleno = {i: [self.tipica(i, hoy - timedelta(days=len(v) - 1 - k)) if x is None else x for k, x in enumerate(v)] for i, v in self.pasado.items()}

    # -------------------------------------------------- tabla de afluentes
    def comparar(self, serie, historia, desde, hasta):
        return W.comparar_con_historia({"from": self.hist["from"], "rain": historia}, desde, hasta, serie)

    def caida(self, ids, dias=7):
        """Lluvia ya caída en esos afluentes en los últimos días completos, contra lo normal. None si falta un día: esto se dice como un hecho, no se rellena.
        measured_to: hasta qué día es de la NASA; los que siguen los estima Open-Meteo."""
        fin = min(self.hoy, *([m.parse_t(self.prevista_at).astimezone(m.ART).date() - timedelta(days=1)] if self.prevista_at else []), self.hoy)
        salto, areas = (self.hoy - fin).days, sum(self.areas[i] for i in ids)
        v = {i: self.pasado[i][len(self.pasado[i]) - salto - dias:len(self.pasado[i]) - salto] for i in ids}
        nasa = [max((d for d, x in (self.af["medida"].get(i) or {}).items() if x is not None), default=None) for i in ids]
        if any(len(x) != dias or None in x for x in v.values()) or None in nasa:
            return None
        desde = fin - timedelta(days=dias - 1)
        normal = sum(self.areas[i] * self.comparar(0, self.hist["rain"][i], desde, fin)["normal_mm"] for i in ids) / areas
        return {"mm": round(sum(self.areas[i] * sum(v[i]) for i in ids) / areas), "normal_mm": round(normal), "from": desde, "to": fin, "measured_to": min(fin, date.fromisoformat(min(nasa)))}

    def grupo(self, g):
        """Lluvia de la temporada de un grupo de afluentes contra todos los años."""
        mes, dia = map(int, REGLAS["temporada_desde"].split("-"))
        desde = date(self.hoy.year if (self.hoy.month, self.hoy.day) >= (mes, dia) else self.hoy.year - 1, mes, dia)
        n = min(125, (self.hoy - desde).days + 1)
        desde = self.hoy - timedelta(days=n - 1)
        r = self.comparar(sum(W.media_areal(self.lleno, self.areas, g)[-n:]), W.media_areal(self.hist["rain"], self.areas, g), desde, self.hoy)
        f = W.media_areal(self.futuro, self.areas, g)[:7] if all(self.futuro[i] for i in W.GRUPOS[g]) else []
        d = self.comparar(sum(f), W.media_areal(self.hist["rain"], self.areas, g), self.hoy + timedelta(days=1), self.hoy + timedelta(days=len(f))) if f else None
        return {"from": desde.isoformat(), **r, "next": d and {"mm": d["mm"], "normal_mm": d["normal_mm"], "ratio": d["ratio"], "days": len(f)}}

    def tabla(self):
        c, out = REGLAS["aporte_afluente"], []
        for rio, subs in self.sub.items():
            for s in subs:
                i = s["id"]
                r = self.comparar(sum(self.lleno[i][-30:]), self.hist["rain"][i], self.hoy - timedelta(days=29), self.hoy)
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
                out.append({"id": i, "name": s["name"], "river": rio, "reaches": s["reaches"], "area_km2": s["area_km2"], "last30": {k: r[k] for k in ("mm", "normal_mm", "ratio", "rank", "years")},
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
        al = pasado.alturas(REGLAS["historia_corregida"])
        niv, ia, ir = al["levels"][rio], date.fromisoformat(al["from"]), date.fromisoformat(self.hist["from"])
        py = "paraguay_arriba" if rio == "clorinda" else "paraguay_medio"  # solo los afluentes que le llegan
        gr = {g: W.media_areal(self.hist["rain"], self.areas, g) for g in (py, "parana_medio")}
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
                 "rain": {g: round(sum(W.media_areal(self.lleno, self.areas, g)[-n:])) for g in gr}}
        fuertes = sorted((f for f in filas if (f["oni"] or 0) >= REGLAS["el_nino"]["fuerte_oni"]), key=lambda f: -f["year"])
        sin = [f for f in filas if f["oni"] is not None and f["oni"] < REGLAS["el_nino"]["umbral_oni"]]
        prom = lambda xs: sum(xs) / len(xs) if xs else None  # noqa: E731
        resto = {"years": len(sin), "rain": {g: round(prom([f["rain"][g] for f in sin])) for g in gr}, "level_m": round(prom([f["level_m"] for f in sin]), 2),
                 "days_over": round(prom([f["days_over"] for f in sin]))}
        # Cuánto más alto estuvo el río por cada 100 mm más de lluvia en su cuenca, mirando todos los años
        g = py if rio == "clorinda" else "parana_medio"
        a, b = [f["rain"][g] for f in filas], [f["level_m"] for f in filas]
        ma, mb = prom(a), prom(b)
        sab, saa, sbb = sum((x - ma) * (z - mb) for x, z in zip(a, b)), sum((x - ma) ** 2 for x in a), sum((z - mb) ** 2 for z in b)
        parecido = None
        if ahora["level_m"] is not None and fuertes:
            parecido = min(fuertes, key=lambda f: sum(abs(f["rain"][q] - ahora["rain"][q]) for q in gr) / 100 + abs(f["level_m"] - ahora["level_m"]))["year"]
        return {"evac_m": evac, "now": ahora, "strong": fuertes, "without": resto, "closest": parecido,
                "slope": {"group": g, "cm_per_100mm": round(sab / saa * 1e4), "corr": round(sab / (saa * sbb) ** 0.5, 2), "years": len(filas)}}

    # -------------------------------------------------- la altura que viene
    def lecturas(self, puerto):
        return {m.parse_t(t).astimezone(m.ART).date(): v for t, v in (self.S.get("h_" + puerto) or {}).get("points", [])}

    def alturas(self, puerto, dia, deducidas=None):
        """Últimos 15 días de un puerto hasta 'dia', con los huecos cortos completados. None si no alcanza. Un caudal (lluvia.CAUDALES) va en miles de m3/s y con su atraso.
        deducidas: un diccionario. Si faltan las últimas lecturas, se deducen con los puertos vecinos (completar.py) y queda anotado ahí."""
        if puerto in W.CAUDALES:
            q = [{t[:10]: x for t, x in (self.S.get(W.CLAVE[k]) or {}).get("points", [])} for k in W.CAUDALES[puerto]]
            fe = [(dia - timedelta(days=k + REGLAS["atraso_caudales_dias"])).isoformat() for k in range(18, -1, -1)]
            v = W.rellenar([sum(x[f] for x in q) / 1000 if all(x.get(f) is not None for x in q) else None for f in fe], REGLAS["hueco_maximo_dias"])[-15:]
            return None if None in v else v
        d = self.lecturas(puerto)
        if deducidas is not None and d and d.get(dia) is None:
            todas = {p: {f: x for f, x in self.lecturas(p).items() if f <= dia} for p in PUERTOS}
            r = completar.deducir(todas, puerto, dia)
            for k in range(r["days"] if r else 0):
                f = dia - timedelta(days=k)
                x = completar.deducir(todas, puerto, f)
                if x:  # si a un día del medio no le alcanza, lo une la recta
                    d[f] = x["value"]
            if r:
                deducidas[puerto] = r
        v = W.rellenar([d.get(dia - timedelta(days=k)) for k in range(18, -1, -1)], REGLAS["hueco_maximo_dias"])[-15:]
        return None if None in v else v

    def lluvias(self, lugares, dia):
        """({lugar: serie hasta 'dia'}, {lugar: lo previsto desde el día siguiente}, cuántos días faltaban). Un día sin dato cuenta como un día típico, nunca como 0 mm."""
        corte = len(next(iter(self.pasado.values()))) - (self.hoy - dia).days
        serie, falta = {}, 0
        for i in self.areas:
            v = self.pasado[i] + self.futuro[i]
            falta = max(falta, sum(x is None for x in v[corte - 30:corte]))
            serie[i] = [self.tipica(i, dia + timedelta(days=k + 1 - corte)) if x is None else x for k, x in enumerate(v)]
        de = lambda g: W.media_areal({i: serie[i][:min(len(serie[j]) for j in W.GRUPOS[g])] for i in W.GRUPOS[g]}, self.areas, g) if g in W.GRUPOS else serie[g]  # noqa: E731
        todo = {g: de(g) for g in lugares}
        return {g: v[:corte] for g, v in todo.items()}, {g: v[corte:] for g, v in todo.items()}, falta

    def tipica(self, i, dia):
        if not hasattr(self, "_tipica"):
            self._tipica = {}
        if (i, dia.month) not in self._tipica:
            ini = date.fromisoformat(self.hist["from"])
            v = [x for k, x in enumerate(self.hist["rain"][i]) if x is not None and (ini + timedelta(days=k)).month == dia.month]
            self._tipica[i, dia.month] = sum(v) / len(v)
        return self._tipica[i, dia.month]

    def repaso(self, ciudad):
        """Cuántos cm de más (+) o de menos (-) dijo la cuenta a 7 días, para hoy, ayer y anteayer. Se rehace con lo que se sabía del río y la lluvia que de verdad cayó."""
        out = []
        for k in range(3):
            s = self.sendas(ciudad, 7 + k)
            real = s and self.alturas(ciudad, s["from"] + timedelta(days=7))
            if not real or len(s["paths"]["normal"]) < 8:
                return None
            out.append(round((s["paths"]["normal"][7] - real[-1]) * 100))
        return out

    def baja_de_verdad(self, puerto):
        """Está más abajo que su máximo de los últimos 7 días por lo menos 'baja_arriba_cm', y ayer no subió."""
        u = m.ultimo(self.S.get("h_" + puerto))
        h = u and self.alturas(puerto, u[0].astimezone(m.ART).date())
        return bool(h and (self.hoy - u[0].astimezone(m.ART).date()).days <= 2 and max(h[-7:]) - h[-1] >= REGLAS["aviso_de_mas"]["baja_arriba_cm"] / 100 - 1e-9 and h[-1] < h[-2])

    def aviso_de_mas(self, ciudad):
        """La frase para cuando la cuenta viene diciendo de más y río arriba ya baja. None si no se cumplen las dos cosas."""
        r = self.repaso(ciudad) if REGLAS["modelo"][ciudad].get("paraguay") and self.baja_de_verdad("concepcion") else None
        if not r or min(r) <= 0 or sum(r) / len(r) < REGLAS["aviso_de_mas"]["cm"]:
            return None
        return {"cm": r, "text": f"Ojo: esta cuenta puede decir de más. En los últimos 3 días se pasó entre {min(r)} y {max(r)} cm a 7 días, y más arriba, en Concepción, el río ya baja."}

    def sendas(self, ciudad, atras=0, lluvia_x=1):
        """Altura por día para {poca, normal, mucha} lluvia, o None si faltan datos del propio puerto.
        Si falta un puerto de río arriba se usa la cuenta de respaldo (su propia altura y la lluvia de cada afluente), y se dice."""
        u, conf = m.ultimo(self.S.get("h_" + ciudad)), REGLAS["modelo"][ciudad]
        if not u:
            return None
        hoy, nino = u[0].astimezone(m.ART).date() - timedelta(days=atras), self.oni[-1][2] >= REGLAS["el_nino"]["umbral_oni"]
        for cual, _ in W.opciones(conf):
            mod = self.modelo["rivers"][ciudad][cual]
            puertos = sorted({p for c in mod["features"] if c[0] in "dnx" and ":" in c for p in c.split(":")[1:] if not p.isdigit()})
            lugares = list(dict.fromkeys(c.split(":")[1] for c in mod["features"] if c[:2] in ("r:", "f:")))
            for atraso in range(REGLAS["atraso_maximo_dias"] + 1):  # si a un puerto le falta la lectura de hoy, la cuenta arranca un día antes
                dia = hoy - timedelta(days=atraso)
                deducidas = {}
                h = {p: self.alturas(p, dia, None if p == ciudad else deducidas) for p in puertos}
                if None in h.values():
                    continue
                cayo, viene, falta = self.lluvias(lugares, dia)
                viene = {g: [x * lluvia_x for x in v] for g, v in viene.items()}  # todos los días previstos: para decir qué pasaría si llueve más, o nada
                if cual in W.ALTO and W.solo_rio_alto(conf, h[ciudad][-1]):
                    mod = self.modelo["rivers"][ciudad].get(W.ALTO[cual], mod)
                x = W.rasgos(mod["features"], h, cayo, min(self.oni[-1][2], self.modelo["oni_max"]), self.modelo["medians"])
                q = "con" if nino else "sin"
                clima, fac = self.modelo["climate_mm_day"][q], {**self.modelo["scenario_factors"][q], "normal": 1.0}
                s = {n: W.trayectoria(h[ciudad][-1], x, mod, lambda g, k, f=f: W.futura(viene[g], clima[g], dia, k, f), REGLAS["tope_dato_raro"], REGLAS["suavizar_dias"]) for n, f in fac.items()}
                t = list(zip(s["poca"], s["normal"], s["mucha"]))
                s = {"poca": [min(v) for v in t], "normal": s["normal"], "mucha": [max(v) for v in t]}
                aviso = []
                if cual == "principal" and conf.get("caudales"):
                    aviso.append(f"Faltan caudales recientes de Brasil: de {conf['caudales'][0]} a {conf['caudales'][-1]} días la cuenta es un poco menos precisa.")
                if cual not in ("principal", "con_caudales"):
                    otros = conf.get("paraguay", []) + ([] if cual == "sin_paraguay" else conf["puertos"] + conf["niveles"])
                    sin = [p for p in dict.fromkeys(otros) if all(self.alturas(p, hoy - timedelta(days=k)) is None for k in range(REGLAS["atraso_maximo_dias"] + 1))]
                    aviso.append("Hoy la cuenta es menos precisa: faltan lecturas recientes de " + " y ".join(PUERTOS[p] for p in sin or otros) + ".")
                for p, r in deducidas.items():
                    que = "Falta la última lectura" if r["days"] == 1 else f"Faltan las últimas {r['days']} lecturas"
                    con = " y ".join(PUERTOS[q] for q in r["with"]).replace(" y I", " e I")
                    aviso.append(f"{que} de {PUERTOS[p]}: usamos una altura deducida con {con}, no medida. 8 de cada 10 veces erró {r['margin_cm']} cm o menos.")
                if falta > REGLAS["lluvia_faltante_dias"]:
                    aviso.append(f"Faltan {falta} de los últimos 30 días de lluvia en algún afluente: esos días cuentan como un día típico.")
                if self.af.get("aviso"):
                    aviso.append(self.af["aviso"])
                elif any(len(v) < 7 for v in viene.values()):
                    aviso.append("Falta el pronóstico de lluvia: usamos la lluvia típica del mes.")
                desde = u[1] if not atras else self.alturas(ciudad, hoy)[-1]
                return {"paths": {n: [v[atraso + d] - v[atraso] + desde for d in range(len(v) - atraso)] for n, v in s.items()}, "model": cual, "learned": mod["learned"], "notice": " ".join(aviso) or None, "from": hoy, "strong_nino": self.oni[-1][2] >= REGLAS["el_nino"]["fuerte_oni"]}
        return None

    def lluvia_dudosa(self):
        """Días en que el satélite y el modelo de lluvia no coinciden ni de cerca. No cambia la cuenta: se avisa."""
        out = []
        for r in self.sub.values():
            for s in r:
                a, b = (self.af.get(k, {}).get(s["id"]) or {} for k in ("medida", "prevista"))
                out += [{"name": s["name"], "date": d, "satellite_mm": round(a[d]), "model_mm": round(b[d])} for d in a if d in b and None not in (a[d], b[d]) and abs(a[d] - b[d]) >= REGLAS["lluvia_que_no_coincide_mm"]]
        return out
