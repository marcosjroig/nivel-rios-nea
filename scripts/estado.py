"""Arma data/estado_parana.json a partir de los insumos. Sin red: mismos insumos, mismo resultado."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

import alto_parana
import bajada
import contraprueba
import evidencia
import fuentes
import frase
import cuenca as cu
import motor as m
import pasado
import porque
import razones
import publicados
import servicios_lluvia
from certeza import MEDIDA, Certeza, rango_en_esta_crecida, redondo
from reglas import REGLAS
from textos import CIUDADES, aviso_fallas, explicar, lago, punto_alto, ya_baja

CRECIDAS = Path(__file__).resolve().parent.parent / "data" / "crecidas.json"
CAUDAL_H = REGLAS["caudal_viejo_horas"]  # los caudales salen un día después que las alturas
TTL_H = REGLAS["dato_viejo_horas"]  # el INA publica una lectura por día (la de las 00:00) y la carga hacia el mediodía

FUENTES = {
    "ina_a5": ("INA, alturas y caudales medidos", "api", "https://alerta.ina.gob.ar/a5/secciones", "alta"),
    "ina_prono": ("INA, pronóstico oficial del Paraná", "parte_oficial", "https://www.ina.gob.ar/alerta/", "alta"),
    "ina_reporte": ("INA, reporte diario", "parte_oficial", "https://alerta.ina.gob.ar/a5/diario/reporte_diario", "alta"),
    "ons": ("ONS Brasil, datos abiertos de embalses", "api", "https://dados.ons.org.br/", "alta"),
    "prefectura": ("Prefectura Naval Argentina, altura de los ríos", "parte_oficial", "https://contenidosweb.prefecturanaval.gob.ar/alturas/", "alta"),
    "dmh": ("DMH Paraguay, altura del río medida", "api", "https://www.meteorologia.gov.py/nivel-rio/indexconvencional.php", "alta"),
    "eby": ("Yacyretá (EBY), resumen diario de la represa", "parte_oficial", "https://www.eby.gov.py/category/nivelembalse/", "alta"),
    "ana": ("ANA Brasil, caudales medidos por hora", "api", "https://www.snirh.gov.br/hidrotelemetria/", "alta"),
    "noticia": ("Noticia cargada a mano", "noticia", None, "baja"),
    "municipio": ("Municipalidad de Corrientes (valor informado, sin enlace)", "noticia", None, "media"),
    "nasa_power": ("NASA POWER, lluvia diaria desde 1981: modelo corregido con mediciones", "modelo", "https://power.larc.nasa.gov/", "media"),
    "noaa": ("NOAA, índice de El Niño (ONI)", "parte_oficial", "https://www.cpc.ncep.noaa.gov/products/analysis_monitoring/ensostuff/ONI_v5.php", "alta"),
    "gdelt": ("GDELT, buscador de noticias (solo contexto)", "noticia", "https://www.gdeltproject.org/", "baja"),
    "open_meteo": ("Open-Meteo, lluvia estimada por modelos", "modelo", "https://open-meteo.com/", "media"),
    "estimacion": ("Cálculo propio (REGLAS.md)", "estimacion", None, "media"),
    "muestra": ("Dato de muestra, no real", "muestra", None, "baja"),
}

# Dónde se mide cada afluente (fuentes.ONS_AFLUENTES y ANA_ESTACIONES): no es el mismo punto que mide el INA
MEDIDO_EN = {"paranaiba": "São Simão", "grande": "Água Vermelha", "tiete": "Nova Avanhandava", "paranapanema": "Rosana", "iguazu": "Salto Caxias", "pantanal": "Porto Murtinho", "ivai_piquiri": "sus últimos puestos"}
PAIS = {"asuncion": "Paraguay"}  # el resto está en Argentina
COTA_REFLUJO = 7.92  # Mendoza y Costanera, en la escala del puerto de Corrientes

# id, nombre, tipo, serie de altura, serie de caudal, alerta, evacuación
NODOS = [
    ("itaipu", "Represa Itaipú", "dam", None, "q_itaipu_out", None, None),
    ("iguazu", "Río Iguazú (Puerto Iguazú)", "gauge", "h_iguazu", "q_andresito", 25.0, 28.0),
    ("posadas", "Posadas", "gauge", "h_posadas", None, 11.0, 12.0),
    ("yacyreta", "Represa Yacyretá", "dam", None, "q_yacyreta_out", None, None),
    ("itati", "Itatí", "gauge", "h_itati", None, 6.8, 7.5),
    ("paso_patria", "Paso de la Patria", "gauge", "h_paso_patria", None, 6.5, 7.0),
    ("asuncion", "Asunción", "gauge", "h_asuncion", None, None, None),
    ("clorinda", "Clorinda (Puerto Pilcomayo)", "gauge", "h_clorinda", "q_clorinda", 5.35, 6.0),
    ("formosa", "Formosa", "gauge", "h_formosa", None, 7.8, 8.3),
    ("confluencia", "Confluencia Paraná-Paraguay", "confluence", None, None, None, None),
    ("corrientes", "Corrientes (Puerto, km 1208)", "gauge", "h_corrientes", None, 6.5, 7.0),
]


def num(v, dec=2):
    if v is None:
        return "sin dato"
    s = f"{v:,.{dec}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def _movio(d):
    if d is None:
        return "No hay lectura del día anterior para comparar"
    cm = round(d * 100)
    return "Está igual que ayer" if cm == 0 else f"{'Subió' if cm > 0 else 'Bajó'} {abs(cm)} cm en un día"


def _signo(v, dec=0):
    return ("+" if v > 0 else "") + num(v, dec)


def construir(ins, cal, ahora: datetime, modo="en_vivo", registro=None, crecidas=None, publicado=None):
    crecidas = crecidas or json.loads(CRECIDAS.read_text("utf-8"))["rivers"]
    S, curva = ins["series"], m.CurvaHQ(cal["hq_corrientes"]["table"])
    lluvias = ins.get("rain", {})
    niv = (m.ultimo(S.get("h_corrientes")) or (None, None))[1]
    qpy = contraprueba.serie_paraguay(S)  # con la altura de Formosa: la curva de Clorinda da de más con el río alto
    evac_py = [m.ultimo(S.get(k)) for k in ("h_formosa", "h_clorinda")]
    tapon = any(u and u[1] >= lim for u, lim in zip(evac_py, (8.3, 6.0)))

    def fila(key, label, value, unit, source, at, dec=2, note=None):
        """Todo número sale con fuente, momento y confianza. Si es una cuenta, lo dice."""
        n, kind, url, conf = FUENTES[source]
        return {"key": key, "label": label, "value": value, "unit": unit, "decimals": dec, "source": source,
                "kind": kind, "at": at.isoformat(timespec="minutes") if at else None,
                "confidence": conf if value is not None else "sin_dato", "note": note}

    def proc(serie_ids):
        out = []
        for k in serie_ids:
            s = S.get(k)
            u = m.ultimo(s)
            if not u:
                continue
            n, kind, url, conf = FUENTES[s["source"]]
            cap = m.parse_t(s["captured_at"])
            out.append({"mode": kind, "source_name": n, "url": url or s.get("url"), "data": k,
                        "observed_at": u[0].isoformat(timespec="minutes"), "captured_at": cap.isoformat(timespec="minutes"),
                        "publication_lag_h": round((cap - u[0]).total_seconds() / 3600, 1), "confidence": conf,
                        "stale": m.vencido(u[0], ahora, CAUDAL_H if k[0] == "q" else TTL_H), "notes": s.get("error")})
        return out

    nodos = []
    for nid, nombre, tipo, sh, sq, al, ev in NODOS:
        meta = ins.get("meta", {}).get(nid, {})
        al, ev = meta.get("alert_m") or al, meta.get("evac_m") or ev
        uh, uq = m.ultimo(S.get(sh)) if sh else None, m.ultimo(S.get(sq)) if sq else None
        h, q = uh[1] if uh else None, uq[1] if uq else None
        d24, d72 = (m.delta(S[sh], 24), m.delta(S[sh], 72)) if uh else (None, None)
        tec, bal, facil, usa = [], None, [], [k for k in (sh, sq) if k]
        estado = m.estado_cauce(h, al, ev) if tipo == "gauge" else "sin_umbral"
        if sh:
            src = S[sh]["source"] if uh else "estimacion"
            t = uh[0] if uh else None
            tec += [fila("level", "Altura en su propia escala", h, "m", src, t),
                    fila("d24", "Cambio en 24 h", d24, "m", src, t),
                    fila("d72", "Cambio en 72 h", d72, "m", src, t)]
            if ev is not None:
                tec += [fila("alert", "Nivel de alerta", al, "m", "ina_reporte", t or ahora), fila("evac", "Marca de evacuación", ev, "m", "ina_reporte", t or ahora)]
            tec.append(fila("datum", "Cero de la escala sobre el nivel del mar", meta.get("datum_masl"), "m", "ina_a5", t,
                            note=None if meta.get("datum_masl") else "Lo completa el INA cuando lo publica."))
            if sh in cal["quantiles"]:
                tec.append(fila("pct", "Días desde 2000 que estuvieron más bajos" if nid != "formosa" else "Días desde 2006 que estuvieron más bajos",
                                m.percentil(h, cal["quantiles"][sh]), "%", "estimacion", t, 1))
        if sq and tipo == "gauge":
            donde = {"iguazu": "Caudal del Iguazú en Andresito", "clorinda": "Caudal del Paraguay"}[nid]
            tec.append(fila("flow", donde, q, "m³/s", S[sq]["source"] if uq else "estimacion", uq[0] if uq else None, 0))

        # --- textos y cálculos propios de cada nodo
        if tipo == "dam" and not uq:
            facil = ["No hay lecturas recientes de esta represa."]
        elif nid == "itaipu":
            t = uq[0]
            vals = {k: m.valor_en(S.get("q_itaipu_" + k), t, 1) for k in ("in", "turb", "spill")}
            b = m.balance_embalse(vals["in"], vals["turb"], vals["spill"], q)
            tec += _embalse(fila, b, "ons", t)
            usa += [k for k in ("q_itaipu_spill", "q_itaipu_in") if k in S]
            d = m.delta(S[sq], 72)
            facil = [f"Itaipú está largando {num(q, 0)} m³/s, unas {num(q / _p50(cal, sq), 1)} veces lo habitual."]
            if b["q_spill"]:
                facil.append("Tiene el vertedero abierto: deja pasar agua que las turbinas no alcanzan a usar.")
            if d is not None:
                facil.append(f"En tres días {'aumentó' if d > 0 else 'redujo'} la salida en {num(abs(d), 0)} m³/s. En Corrientes eso se nota entre {' y '.join(map(str, contraprueba.llegada('itaipu', 'corrientes', niv)))} días después.")
        elif nid == "yacyreta":
            t, qi = uq[0], m.valor_en(S.get("q_yacyreta_in"), uq[0], 1)
            tec += _embalse(fila, m.balance_embalse(q_in=qi, q_out=q, q_spill=m.valor_en(S.get("q_yacyreta_spill"), t, 1)), "ina_a5", t, "eby")
            if (S.get("q_yacyreta_in") or {}).get("source") == "eby":  # la represa publica lo que espera que entre, no lo medido
                _, k_, _, c_ = FUENTES["eby"]
                for x in tec:
                    if x["key"] == "q_in" and x["value"] is not None:
                        x.update(source="eby", kind=k_, confidence=c_, note="Es lo que la represa esperaba que entrara ese día.")
            bal = m.residuo(S.get("q_yacyreta_in"), [("Itaipú, salida", S.get("q_itaipu_out"), cal["travel_h"]["itaipu_yacyreta"]),
                            ("Iguazú en Andresito", S.get("q_andresito"), cal["travel_h"]["itaipu_yacyreta"])], cal["residual_std_m3s"]["yacyreta"])
            bal["meaning"] = "Agua que entra a Yacyretá y no viene ni de Itaipú ni del Iguazú: arroyos y lluvia de Misiones y Paraguay."
            lago = m.ultimo(S.get("h_lago_yacyreta"))
            if lago:
                tec.append(fila("lake", "Nivel del lago sobre el nivel del mar", lago[1], "m", "eby", lago[0]))
            usa += [k for k in ("q_yacyreta_in", "q_yacyreta_spill", "h_lago_yacyreta") if k in S]
            d = m.delta(S[sq], 24)
            facil = [f"Yacyretá está largando {num(q, 0)} m³/s, unas {num(q / _p50(cal, sq), 1)} veces lo habitual."]
            if d is not None:
                facil.append(f"Es {num(abs(d), 0)} m³/s {'más' if d > 0 else 'menos'} que el día anterior. En Corrientes se nota entre {' y '.join(map(str, contraprueba.llegada('yacyreta', 'corrientes', niv)))} días después.")
        elif nid == "confluencia":
            facil = ["Acá se juntan el Paraná y el Paraguay, un poco antes de Corrientes.",
                     "Cuando los dos vienen altos, el agua de uno frena a la del otro y el río tarda más en bajar."]
            if tapon:
                facil.append("Hoy el Paraguay está muy crecido, así que ese freno está activo.")
            usa = ["q_yacyreta_out", "h_formosa"]
            y, p = m.ultimo(S.get("q_yacyreta_out")), m.ultimo(qpy)
            tec = [fila("qp", "Llega por el Paraná (Yacyretá)", y and y[1], "m³/s", "ina_a5", y and y[0], 0),
                   fila("qy", "Llega por el Paraguay", p and p[1], "m³/s", "estimacion", p and p[0], 0, "Calculado con la altura de Formosa.")]
        elif h is not None:
            facil = [f"El río está en {num(h)} m. {_movio(d24)}."]
            if ev is not None:
                dif = h - ev
                facil.append(f"Está {num(abs(dif))} m por {'encima' if dif >= 0 else 'debajo'} del nivel de evacuación de este puerto ({num(ev)} m).")

        if nid == "iguazu" and q is not None:
            r = q / _p50(cal, "q_andresito")
            facil.append("El Iguazú trae " + ("más agua que lo habitual." if r > 1.3 else "menos agua que lo habitual." if r < .7 else "un caudal cercano al habitual.")
                         + " La escala de Puerto Iguazú también siente lo que larga Itaipú: por eso puede marcar alto aunque el Iguazú esté tranquilo.")
        tope = next((c["max"][1] for c in cal["cities"] if c["id"] == nid and c["max"]), None)
        if h is not None and tope and h > tope:
            estado = "record"
            facil.append(f"Es la altura más alta medida acá. El récord anterior era de {num(tope)} m, en 1983.")
        if nid == "formosa":
            facil.append("Es una escala distinta a la de Clorinda: los metros de una y otra no se comparan.")
        if nid == "corrientes" and h is not None:
            t = uh[0]
            q = curva.caudal(h)
            pend = curva.cm_por_1000(h)
            fuera = "" if curva.en_rango(h) else " Altura fuera de la curva: valor extrapolado."
            tec += [fila("flow", "Caudal según la curva altura-caudal", round(q), "m³/s", "estimacion", t, 0, "Hasta 6,5 m, curva del INA; más arriba, corregida con la suma de los ríos." + fuera),
                    fila("slope", "Suba por cada 1.000 m³/s más", round(pend, 1), "cm", "estimacion", t, 1),
                    fila("reflux", "Cota de reflujo, Mendoza y Costanera", COTA_REFLUJO, "m", "municipio", t)]
            std = next(b for lim, b in cal["residual_std_m3s"]["corrientes"] if h < lim)
            sq_ = {"points": [[a, curva.caudal(v)] for a, v in S[sh]["points"]]}
            bal = m.residuo(sq_, [("Yacyretá, salida", S.get("q_yacyreta_out"), 24 * contraprueba.dia_fuerte(h)),
                                  ("Paraguay, con la altura de Formosa", qpy, 0)], std)
            r = bal["residual_m3s"]
            bal["meaning"] = "Diferencia entre lo que pasa por Corrientes y lo que llega por los dos ríos. " + _leer_residuo(
                r, std, cal["residual_mean_m3s"]["corrientes_sobre_6_5m"] if h >= 6.5 else 0)
            usa += ["q_yacyreta_out", "h_formosa"]
            pico = contraprueba.dia_fuerte(h)
            y1, y0 = (m.valor_en(S.get("q_yacyreta_out"), t - timedelta(days=k)) for k in (pico, pico + 3))
            dp = m.delta(qpy, 72)
            if None not in (y1, y0, dp):
                dy = y1 - y0
                if dy > 0 and dp > 0:
                    facil.append("Empujan los dos ríos: " + (f"más el Paraná, por el agua que largó Yacyretá hace unos {pico} días." if dy >= dp else "más el Paraguay, que viene muy crecido."))
                elif dy > 0:
                    facil.append(f"Empuja sobre todo el Paraná, por el agua que largó Yacyretá hace unos {pico} días.")
                elif dp > 0:
                    facil.append("Empuja sobre todo el Paraguay; por el Paraná está llegando menos agua.")
                else:
                    facil.append("Está llegando menos agua por los dos ríos.")
            pl = lluvias.get("local", {})
            des = m.estado_desagues(h, COTA_REFLUJO, pl.get("prob_today") if pl.get("source") != "muestra" else None)
            if des.startswith("reflujo"):
                facil.append("Ojo con los desagües: el río está más alto que las alcantarillas de Mendoza y Costanera, y puede salir agua por ahí aunque no desborde la Costanera.")

        if bal and bal["uncertainty_m3s"] and niv is not None:
            pend = curva.cm_por_1000(niv) / 1000
            bal["uncertainty_cm_range"] = [-round(bal["uncertainty_m3s"] * pend), round(bal["uncertainty_m3s"] * pend)]
        if bal is None:
            bal = {"out_m3s": None, "residual_m3s": None, "uncertainty_m3s": None, "uncertainty_cm_range": None, "inputs_used": [],
                   "missing_sensors": [] if tipo == "confluence" else ["aforo de caudal en este punto"] if not sq else [], "meaning": "En este punto no se calcula balance."}
        bal.setdefault("uncertainty_cm_range", None)
        prov = proc(usa)
        serie_tend = sh or sq
        dt = m.delta(S[serie_tend], 24) if serie_tend and m.ultimo(S.get(serie_tend)) else None
        lim = 0.02 if sh else 300
        ref = "q_corrientes" if nid == "corrientes" else sq
        nodo = {"id": nid, "name": nombre, "type": tipo, "status": estado,
                "trend": None if dt is None else "sube" if dt >= lim else "baja" if dt <= -lim else "estable",
                "stale": any(p["stale"] for p in prov[:1]) or (tipo != "confluence" and not prov),
                "main": {"level_m": h, "delta_24h_m": d24, "flow_m3s": round(q) if q is not None else None,
                         "delta_24h_m3s": dt if not sh and dt is not None else None, "source": prov[0]["mode"] if prov else "estimacion"},
                "flow_ratio": round(q / _p50(cal, ref), 2) if q and ref else None,
                "easy_summary": " ".join(facil) or "No hay lecturas recientes de este punto.",
                "technical": tec, "hydrology_balance": bal, "provenance": prov}
        if nid == "iguazu" and uq:  # se muestra su caudal: la tendencia tiene que ser la del caudal, no la de la altura del puerto
            dq = m.delta(S[sq], 24)
            nodo["main"]["flow_trend"] = None if dq is None else "sube" if dq >= 0.03 * q else "baja" if dq <= -0.03 * q else "estable"
        if nid == "corrientes":
            nodo["drainage"] = {"status": des if h is not None else "sin_dato", "reflux_level_m": COTA_REFLUJO, "place": "Mendoza y Costanera", "source": "municipio"}
        nodos.append(nodo)

    # --- matriz de lluvias. Los milímetros de los próximos 3 días son el promedio de NOAA y MET Noruega; solo si faltan los dos, los de Open-Meteo
    matriz, control = [], servicios_lluvia.revisar(ins, ahora)
    for reg in cal["rain"]["regions"]:
        r = lluvias.get(reg["id"])
        f = {"id": reg["id"], "name": reg["name"], "lag_by_city": {k: [24 * x for x in contraprueba.llegada_lluvia(reg["id"], k, niv) or ()] or v for k, v in reg["lag_by_city"].items()}, "local": bool(reg.get("local")), "last5_mm": None, "prob_today": None, "next3_mm": None,
             "trend": None, "impact_cm": None, "impact_note": None, "kind": "sin_dato", "confidence": "sin_dato", "at": None}
        if r:
            dias = r.get("daily_mm")
            api = m.indice_antecedente(dias) if dias else r["last5_mm"] * 0.8
            _, kind, _, conf = FUENTES[r["source"]]
            f.update(last5_mm=r["last5_mm"], prob_today=r["prob_today"], next3_mm=r.get("next3_mm"), kind=kind, confidence=conf,
                     at=r["captured_at"], api_mm=round(api), stale=m.vencido(m.parse_t(r["captured_at"]), ahora, TTL_H))
        p3 = control["zones"][reg["id"]]["3"]
        if p3["best_mm"] is not None:
            f.update(next3_mm=p3["best_mm"], next3_low_mm=p3["low_mm"], next3_high_mm=p3["high_mm"], next3_by=p3["best_by"], next3_text=p3["text"], kind="modelo", confidence="media")
        elif r and r.get("next3_mm") is not None:
            a, b = m.parse_t(r["captured_at"]).astimezone(m.ART), ahora.astimezone(m.ART)
            f.update(next3_by=["open_meteo"], next3_text=f"Unos {r['next3_mm']} mm en 3 días, según el último dato, del {a.day}/{a.month}." if a.date() != b.date() else None)
        if r:
            sig = f["next3_mm"]
            f["trend"] = ("aumenta" if sig > r["last5_mm"] * .8 and sig > 20 else "afloja" if sig < r["last5_mm"] * .3 else "se mantiene") if sig is not None \
                else ("se mantiene" if r["prob_today"] >= 50 else "afloja")
            if reg.get("local"):
                f["impact_note"] = "No sube el río: carga los desagües"
            elif niv is not None:
                im = m.impacto_lluvia(r["last5_mm"], api, reg, curva, niv)
                f.update(impact_cm=im["dh_cm"], impact_dq_m3s=im["dq_m3s"], runoff=im["runoff"],
                         impact_note="Es un cálculo aproximado: el Paraguay crecido frena la salida" if tapon else "Orientativo")
        matriz.append(f)

    # --- una vista por ciudad
    por_id = {n["id"]: n for n in nodos}
    out, viejo = ins.get("outlook_ina"), None
    if out and m.vencido(m.parse_t(out["at"]), ahora, REGLAS["vista"]["reporte_viejo_horas"]):
        viejo, out = out, None  # un texto de hace más de 4 días ya no orienta: se avisa y queda el enlace
    ciudades = []
    ult = m.ultimo(S.get("h_corrientes"))
    lluvia_cuenta, base_lluvia = servicios_lluvia.para_la_cuenta(ins, ahora)
    cuenca = cu.Cuenca({**ins, "lluvia_afluentes": {**lluvia_cuenta, "aviso": base_lluvia["text"]}}, S, ult[0].astimezone(m.ART).date() if ult else ahora.date())
    sendas = {r: cuenca.sendas(r) for r in REGLAS["modelo"]}
    demas = {r: cuenca.aviso_de_mas(r) for r in REGLAS["modelo"]}
    base = {"groups": {g: cuenca.grupo(g) for g in cu.W.GRUPOS}, "tributaries": cuenca.tabla(), "nino": cuenca.nino(crecidas),
            "compare": {r: cuenca.comparacion(r, crecidas[r]["evac_m"]) for r in ("corrientes", "clorinda")},
            "news": ins.get("noticias") or [], "rain_at": cuenca.prevista_at, "rain_doubt": cuenca.lluvia_dudosa(), "wide_days": REGLAS["rango_ancho_dias"], "rain_compared": REGLAS["lluvia_comparada"]}
    base["rain_check"], base["rain_used"] = control, base_lluvia
    cu.misma_lluvia(base)
    for t in base["tributaries"]:
        t["deduced"] = evidencia.deducido(S, cuenca.hoy, t["id"]) if t["id"] in ("bermejo", "pilcomayo") else None
        t["flow_place"] = MEDIDO_EN[t["id"]] if t["flow_m3s"] is not None else None
    for x in base["compare"].values():  # la cuenta incluye el día de partida: se saca, para que sean los 180 días siguientes
        for f in x["strong"]:
            f["days_over"] -= f["level_m"] >= x["evac_m"]
    alto_p = alto_parana.seguro(S)
    for c in cal["cities"]:
        serie = "h_" + c["id"]
        obs = [{"date": a[:10], "level_m": v} for a, v in (S.get(serie) or {}).get("points", [])][-31:]
        ev = next((f["value"] for f in por_id[c["id"]]["technical"] if f["key"] == "evac"), None)
        ref = [{"label": "Evacuación", "level_m": ev, "source": "ina_reporte"}] if ev else []
        if c["max"]:
            ref.append({"label": c["max"][0], "level_m": c["max"][1], "source": "ina_a5"})
        if c["id"] == "corrientes":
            ref.append({"label": "Promedio de diciembre", "level_m": cal["december_mean_m"], "source": "estimacion"})
        elif serie in cal["quantiles"]:
            ref.append({"label": "Altura habitual", "level_m": _p50(cal, serie), "source": "estimacion"})
        propio, baja = _proyeccion(c, S, sendas, crecidas, ev, (out or {}).get("peak", {}).get(c["fall"]["like"] or c["id"]), _p50(cal, serie) if serie in cal["quantiles"] else None)
        if baja and not baja.get("stable"):
            baja["agree"] = porque.por_que_baja(c["id"], S, sendas.get(c["id"]), cuenca)
            baja["over"] = demas.get(c["id"] if c["id"] in REGLAS["modelo"] else c["fall"]["like"])
            if baja["over"] and c["id"] not in REGLAS["modelo"]:  # la medida es del vecino: se dice
                baja["over"] = {**baja["over"], "text": baja["over"]["text"].replace("se pasó", f"se pasó, en {CIUDADES[c['fall']['like']]},")}
        pais = PAIS.get(c["id"], "Argentina")
        texto = (out or {}).get("cities", {}).get(c["id"])
        parte = out
        if viejo and c["id"] in viejo["cities"]:
            parte, texto = viejo, "No tenemos un reporte nuevo del INA. El último que leímos ya es viejo."
        if baja and not baja.get("stable"):
            baja["evidence"] = evidencia.seguro(c["id"], S, cuenca, base, alto_p, baja, propio["points"], ins.get("forecast_ina"), niv, texto if parte is out else None)
            if baja["evidence"]:
                baja["evidence"]["reasons"] = razones.seguro(c["id"], S, cuenca, base, baja["evidence"], propio["points"], niv)
                baja["evidence"]["short"] = razones.sin_repetir(baja["evidence"]["short"], baja["evidence"]["reasons"])
        rec = c["max"][1] if c["max"] else None
        cruza, temprano, tarde = (next((p["date"] for p in propio["points"] if rec and p[k] >= rec), None) for k in ("level_m", "high_m", "low_m"))
        ciudades.append({"id": c["id"], "name": c["name"], "intro": c["intro"], "upstream": [_llegada(u, c["id"], niv) for u in c["upstream"]], "observed": obs,
                         "fall": baja, "track": publicados.bloque(c["id"], S, publicado, cuenca), "own": {**propio, "kind": "estimacion", "confidence": "media"},
                         "record": {"level_m": rec, "already": bool(rec and obs and obs[-1]["level_m"] >= rec), "own_estimate_date": cruza,
                                    "own_estimate_range": [temprano, tarde] if cruza else None},
                         "ina": ins.get("forecast_ina") if c["id"] == "corrientes" else None,
                         "emergency": {"country": pais, "phone": REGLAS["emergencias"][pais]["telefono"], "who": REGLAS["emergencias"][pais]["avisa"]},
                         "outlook": {"text": texto, "at": parte["at"], "source": parte["source"]} if texto else None, "references": ref})
    for n in nodos:  # la explicación usa el estado completo: causas, viajes y pronóstico
        n["easy"] = explicar(n, por_id, {c["id"]: c for c in ciudades}, S, cal)
        n["easy_summary"] = " ".join(x["text"] for x in n["easy"][:2])
    base["why_days"] = {r: porque.dias_nino(base["nino"], r) for r in base["compare"]}
    imp = cu.leer("impacto_afluentes.json")
    for c in ciudades:
        c["why"] = {"curve": porque.curva(c, por_id, S, base), "upstream": porque.rio_arriba(c, por_id, S),
                    "rain": porque.lluvias(c, matriz, base["rain_check"]), "tributaries": porque.afluentes(c, base, imp), "learning": porque.aprende(c)}
    base["why_compare"] = {r: porque.comparacion(x, r) for r, x in base["compare"].items()}
    base["balance"] = contraprueba.seguro(S)
    base["upper_parana"] = alto_p
    base["why_dams"], base["why_nino"] = porque.represas(por_id, S, base["tributaries"]), porque.nino(base["nino"])
    usadas = {"ina_reporte", "noaa", "municipio", "estimacion", "gdelt"} | {s["source"] for s in S.values()} | {r["source"] for r in lluvias.values()}
    usadas |= {x["source"] for x in (ins.get("forecast_ina"), out) if x}
    if (ins.get("lluvia_afluentes") or {}).get("medida"):
        usadas.add("nasa_power")
    if (ins.get("lluvia_afluentes") or {}).get("prevista"):
        usadas.add("open_meteo")
    cor = nodos[-1]
    u = m.ultimo(S.get("h_corrientes"))
    return {
        "schema_version": "1.3", "generated_at": ahora.isoformat(timespec="minutes"), "mode": modo, "live": fuentes.en_vivo(),
        "headline": {"station": "corrientes", "level_m": niv, "delta_24h_m": cor["main"]["delta_24h_m"], "channel_status": cor["status"],
                     "drainage_status": cor.get("drainage", {}).get("status"), "observed_at": u[0].isoformat(timespec="minutes") if u else None, "ttl_h": TTL_H, "ttl_flow_h": CAUDAL_H},
        "sources": {k: {"name": v[0], "kind": v[1], "url": v[2], "confidence": v[3]} for k, v in FUENTES.items() if k in usadas},
        "nodes": nodos, "rain_matrix": matriz,
        "cities": ciudades, "basin": base,
        "fetch_log": registro or [], "fetch_warning": aviso_fallas(registro),
    }


def _proyeccion(c, S, sendas, crecidas, evac, pico_oficial, habitual=None):
    """Curva, sombra y fechas de una ciudad. Asunción no tiene cuenta propia: copia los CAMBIOS de Clorinda, alineados por fecha."""
    i, u, f = c["id"], m.ultimo(S.get("h_" + c["id"])), c["fall"]
    if not u:
        return {"points": [], "missing": ["altura de " + c["name"]], "notice": None}, None
    hoy, h0 = u[0].astimezone(m.ART).date(), u[1]
    if not f["events"]:
        x = MEDIDA[i]
        pts = bajada.estable(hoy, h0, x["margin_cm"])
        ks = sorted(int(k) for k in x["levels"])
        for d, p in enumerate(pts, 1):
            k = str(next(k for k in ks if k >= d))
            p["pct"] = redondo(min(x["levels"][k]["pct"], x["this_flood"][k]["pct"]))
        return {"points": pts, "missing": [], "notice": None}, {"stable": True, "phrase": frase.elegir(hoy, h0, None, pts, None, None), "basis": f["basis"], "lake": lago(S["h_" + i], habitual), "certainty": {"measured": True, "days": x["days"], "seasons": x["seasons"]}}
    ref = i if i in REGLAS["modelo"] else f["like"]
    s = sendas.get(ref)
    if not s:
        return {"points": [], "missing": ["altura reciente de " + CIUDADES[ref]], "notice": None}, None
    paths = s["paths"]
    if ref != i:  # la lectura puede ser de otro día que la del vecino: se suma también lo que el vecino ya cambió desde entonces
        n = (s["from"] - hoy).days
        if -3 <= n < 0:  # esta lectura es más nueva: se copian los cambios del vecino desde ese día en adelante
            paths = {k: [h0 + x - v[-n] for x in v[-n:]] for k, v in paths.items()}
        antes = m.valor_en(S["h_" + ref], u[0], 24) if n >= 0 else None
        if n < -3 or (n >= 0 and antes is None):
            return {"points": [], "missing": [f"altura de {CIUDADES[ref]} del mismo día"], "notice": None}, None
        if n >= 0:
            ya = [m.valor_en(S["h_" + ref], u[0] + timedelta(days=k), 24) for k in range(n)]
            ya = [antes if v is None else v for v in ya]
            paths = {k: [h0 + x - antes for x in ya + v] for k, v in paths.items()}
    otro = "h_corrientes" if i in ("formosa", "clorinda", "asuncion") else "h_clorinda"
    uo, up = m.ultimo(S.get(otro)), m.ultimo(S.get("h_clorinda"))
    alto = i not in ("formosa", "clorinda", "asuncion") and bool(up and up[1] >= REGLAS["modelo"]["clorinda"]["evac_m"])
    cert = Certeza(ref, s["model"], h0 if ref == i else m.ultimo(S["h_" + ref])[1], hoy, alto, s["strong_nino"])
    if ref != i:
        cert.motivo = "vecino"
    r = bajada.proyectar(hoy, h0, paths, cert, evac, pico_oficial)
    niv = r["peak"]["level_m"]
    r["peak"] = {**punto_alto(r["points"], hoy.isoformat(), h0, niv, pico_oficial, f["like"] or i, ya_baja(S["h_" + i], niv - h0)), "top_m": r["peak"]["top_m"], "pct": r["peak"]["pct"], "top8_m": None if (t8 := cert.tope()) is None else round(niv + t8 / 100, 2),
                 "sure": f"{r['peak']['pct']} % seguro de que no pasa de {num(r['peak']['top_m'])} m" if r["peak"]["pct"] else cert.sin() if cert.motivo else "sin %: pasó muy pocas veces para medirlo"}
    x, al = MEDIDA[ref][s["model"]]["situations"], pasado.alturas(REGLAS["historia_corregida"])
    ini, serie = date.fromisoformat(al["from"]), al["levels"][otro[2:]]
    de = lambda e: serie[k] if 0 <= (k := (date.fromisoformat(e["peak_date"]) - ini).days) < len(serie) else None  # noqa: E731
    r |= bajada.contexto(bajada.juntar(crecidas, f["events"]), niv, uo and uo[1], de)
    r["certainty"] = {"measured": cert.motivo is None, "reason": cert.motivo, "levels": {k: cert.pct("levels", k) for k in ("3", "7", "14", "30")}, "highest_tested_m": cert.alto,
                      "days": cert.s["days"], "seasons": cert.s["seasons"], "days_all": sum(v["days"] for v in x.values()), "from": MEDIDA[ref][s["model"]]["from"][:4],
                      "error_cm": {k: cert.s["error_cm"][k]["error"] for k in ("3", "7", "14", "30")}, "high_paraguay": alto, "this_flood": cert.ahora, "range_this_flood": rango_en_esta_crecida(i) if cert.ahora else None,
                      "blocks": {k: v for k in cert.s["certainty"]["blocks"] if (v := cert.pct("blocks", k))}, "chance": cert.chance["below_evac" if r["below_evac"] else "minus_1m"],
                      "like_1983": (cert.s["years"] or {}).get("1982/83") if alto or i == "clorinda" else None}
    r["certainty"]["learned"] = {**s["learned"], "fallback": s["model"] == "respaldo", "flows": s["model"] == "con_caudales", "paraguay": s["model"] == "principal" and bool(REGLAS["modelo"][ref].get("paraguay"))}
    pts = r.pop("points")
    r["phrase"] = frase.elegir(hoy, h0, evac, pts, r["below_evac"], frase.MEDIDA[ref][s["model"]] if ref == i else None)
    return {"points": pts, "missing": [], "notice": s["notice"]}, {**r, "stable": False, "basis": f["basis"], "borrowed": ref != i}


def _llegada(u, ciudad, h):
    """Los días medidos según la altura del río; donde no se midieron, los de calibracion.json."""
    d = contraprueba.llegada(u["node"], ciudad, h)
    return {**u, "lag_h": [24 * x for x in d], "basis": "medido"} if d else u


def _p50(cal, clave):
    return dict((p, v) for p, v in cal["quantiles"][clave])[50]


def _leer_residuo(r, std, media):
    if r is None:
        return "Falta un dato para calcularla."
    if r < media - 2 * std:
        return ("Llega mucha más agua que la que mide la curva del puerto, más de lo habitual incluso en crecidas. "
                "Puede estar extendida en los bañados o pasar fuera del cauce, y también puede fallar alguna de las curvas de altura y caudal. Este balance no cierra: tomarlo con cuidado.")
    if r > media + 2 * std:
        return "Hay un aporte importante sin medir, probablemente lluvia local o arroyos."
    return "Está dentro de lo habitual para esta altura del río."


def _embalse(fila, b, src, t, vierte=None):
    aviso = "La fuente no lo publica por separado."
    return [fila("q_in", "Entra al embalse (Q entrada)", b["q_in"], "m³/s", src, t, 0, None if b["q_in"] is not None else "Lo completa la próxima lectura automática."),
            fila("q_turb", "Pasa por las turbinas (Q turbinado)", b["q_turb"], "m³/s", src if b["q_turb"] is None else "estimacion", t, 0,
                 aviso if b["q_turb"] is None else "Salida total menos vertido."),
            fila("q_spill", "Pasa por el vertedero (Q vertido)", b["q_spill"], "m³/s", src if b["q_spill"] is None else vierte or src, t, 0, aviso if b["q_spill"] is None else None),
            fila("q_out", "Sale en total", b["q_out"], "m³/s", src, t, 0),
            fila("dv", "Cambio de agua guardada (dV/dt = entrada − salida)", b["dv_dt"], "m³/s", "estimacion", t, 0)]
