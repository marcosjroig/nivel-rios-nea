"""Escribe el "por qué decimos esto" de cada gráfica y tabla. Orden y reglas: REGLAS.md, sección 3.

Si falta un dato, la frase que lo usa no se escribe.
"""
from __future__ import annotations

import acuerdo
import motor as m
from contraprueba import llegada
from reglas import REGLAS
from certeza import de_cada_10
from cuenca import PUERTOS
from textos import CIUDADES, entre, fecha, miles, plazo

G = REGLAS["nombres_grupos"]
PARANA = ("corrientes", "paso_patria", "itati", "posadas")


def num(v):
    return f"{v:.2f}".replace(".", ",")


def exacto(v):
    return f"{v:,}".replace(",", ".")


def lista(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + (" e " if xs[-1].lower().startswith("i") else " y ") + xs[-1]


def cm(v):
    return f"{abs(round(v * 100))} cm"


def contra_normal(r):
    c = REGLAS["lluvia_comparada"]
    if r is None:
        return None
    return "muchísimo más que lo normal" if r >= c["muchisima"] else "más que lo normal" if r >= c["mucha"] else "menos que lo normal" if r <= c["poca"] else "parecido a lo normal"


def puesto(g):
    if g["rank"] == 1:
        return f" Es lo más lluvioso de los {g['years']} años con datos."
    return f" Es el {g['rank']}.º más lluvioso de los {g['years']} años con datos." if g["rank"] <= 5 else ""


def lluvia_temporada(g, nombre):
    return f"En {nombre} llovieron {g['mm']} mm desde el {fecha(g['from'])}. Lo normal son {g['normal_mm']}.{puesto(g)}"


def lluvia_prevista(gs):
    """Una frase con lo que se espera en cada grupo de afluentes para los próximos días."""
    xs = [(k, g["next"]) for k, g in gs if g["next"]]
    if not xs:
        return None
    return f"Para los próximos {xs[0][1]['days']} días se esperan " + lista([f"{n['mm']} mm en {G[k].split(' (')[0]} ({contra_normal(n['ratio'])}: {n['normal_mm']} mm)" for k, n in xs]) + "."


def tramos(puntos, pico):
    """Velocidad de bajada por tramos desde el pico, en cm por día. Junta los que van casi igual."""
    if not puntos:
        return []
    k0 = max((i for i, p in enumerate(puntos) if p["date"] <= pico), default=-1)
    out, i = [], max(0, k0)
    for largo in (7, 14, 21):
        j = min(i + largo, len(puntos) - 1)
        if j - i < 4:
            break
        x = {"from": puntos[i + 1 if out or k0 >= 0 else i]["date"], "to": puntos[j]["date"], "days": j - i, "cm_day": (puntos[j]["level_m"] - puntos[i]["level_m"]) * 100 / (j - i)}
        if out and abs(out[-1]["cm_day"] - x["cm_day"]) < 2.5:
            y = out[-1]
            n = y["days"] + x["days"]
            y.update(to=x["to"], days=n, cm_day=(y["cm_day"] * y["days"] + x["cm_day"] * x["days"]) / n)
        else:
            out.append(x)
        i = j
    return out


def _vel(t):
    v = abs(t["cm_day"])
    if v < 0.75:
        return "quedaría casi quieto"
    return ("bajaría" if t["cm_day"] < 0 else "volvería a subir") + (" alrededor de 1 cm por día" if round(v) == 1 else f" unos {round(v)} cm por día")


def _cambio_q(serie, nombre, dias=7):
    u, d = m.ultimo(serie) if serie else None, m.delta(serie, 24 * dias) if serie else None
    if not u or d is None:
        return None, None
    antes = u[1] - d
    if abs(d) < 0.03 * antes:
        d3 = m.delta(serie, 72) or 0  # lo mismo que hace una semana, pero con una suba y una baja en el medio
        return 0, f"{nombre} suelta casi lo mismo que hace {dias} días: {miles(u[1])} m³/s" + (f", aunque en los últimos 3 días {'subió' if d3 > 0 else 'bajó'} {miles(d3)} m³/s" if abs(d3) >= 0.03 * u[1] else "")
    return d, f"{nombre} suelta {'más' if d > 0 else 'menos'} agua que hace {dias} días: pasó de {miles(antes)} a {miles(u[1])} m³/s"


def impacto(c, base, imp, sube=False):
    """Qué hizo el río otras veces cuando llovió muy fuerte en los afluentes que más pesan, y cuánta lluvia se espera ahí."""
    if c["id"] == "posadas":
        return ""
    rio = "corrientes" if c["id"] in PARANA else "clorinda"
    x = imp["rain"][rio]
    t = [a for a in base["tributaries"] if x[a["id"]]["rose_pct"] >= REGLAS["impacto_afluente"]["minimo_pct"] and c["id"] in a["reaches"]]
    if not t:
        return ""
    t = sorted(t, key=lambda a: -x[a["id"]]["cm"])[:REGLAS["impacto_afluente"]["cuantos"]]
    s = ""
    con = [a for a in t if a["next7"] and a["next7"]["max5_mm"] is not None]  # la marca se midió en 5 días: se compara con 5
    if con:  # primero lo de ahora; después lo que pasó otras veces
        m7 = max(con, key=lambda a: a["next7"]["max5_mm"] / x[a["id"]]["mm5"])
        n, tope = m7["next7"]["max5_mm"], x[m7["id"]]["mm5"]
        s = (f" La lluvia que viene ahora: de los afluentes que más hacen subir el río, donde más se espera es en {m7['name']}, {n} mm en 5 días. " + (f"Es comparable a la de otras veces que el río creció mucho: podría {'seguir subiendo' if sube else 'volver a subir'}." if n >= 0.8 * tope else f"Alcanza para que {'siga subiendo o tarde más en bajar' if sube else 'baje más despacio'}." if n >= 0.4 * tope else "Es poco comparado con otras veces que el río creció mucho."))
    s += f" En otras crecidas, no en esta: cuando en 5 días llovió muy fuerte en uno de esos afluentes, el río en {CIUDADES[rio]} subió así: " + "; ".join(
        f"{a['name']} (unos {x[a['id']]['mm5']} mm), unos {x[a['id']]['cm']} cm en unos {x[a['id']]['days']} días" for a in t) + ". Casi siempre llovía en varios a la vez."
    return s


def cuanto_creerle(c):
    """Qué quiere decir el % y cuánto erró la cuenta en otros años y en esta crecida (data/certeza.json)."""
    z, copia = c["fall"]["certainty"], c["fall"]["borrowed"]
    e, a = z["error_cm"], z["this_flood"]
    de = CIUDADES["clorinda"] if copia else c["name"]
    s = "«80 % seguro» quiere decir que, cuando probamos la cuenta, 80 de cada 100 veces la realidad cayó dentro de lo que mostramos. "
    if z["measured"]:
        s += "Si da distinto en todos los años, en los días con el Paraguay alto o en esta crecida, mostramos el número más bajo. " if z["high_paraguay"] else "Si en esta crecida acierta menos que en otros años, mostramos el número más bajo. "
    elif z["reason"] == "vecino":
        s += f"Acá no damos un porcentaje: todavía no medimos cuánto acierta. Copiamos lo que cambiaría el río en {de}, que está enfrente, y suponemos que acá cambia igual. "
    elif z["reason"] == "alto":
        s += f"Para las fechas no damos un porcentaje: en los años probados el río nunca pasó de {num(z['highest_tested_m'])} m. Para las alturas, contamos solo lo que acertó en esta crecida. "
    else:
        s += "Hoy no damos un porcentaje: la cuenta se probó con el río más alto que ahora. "
    if b := z["blocks"]:
        s += "Las alturas acertaron así: " + "; ".join(f"del día {k.replace('-', ' al ')}, {v // 10} de cada 10 veces" for k, v in b.items()) + ". "
    s += (f"La probamos {'en ' + de + ' ' if copia else ''}sin saber el final ni la lluvia que venía, en {exacto(z['days'])} días de {z['seasons']} temporadas desde {z['from']}. "
          f"En promedio le erró por {e['3']} cm a 3 días, {e['7']} a 7, {e['14']} a 14 y {e['30']} a 30. ")
    if a and a["tests"].get("7"):
        x = a["tests"]["7"]
        s += (f"En esta crecida, a 7 días erró {x['error']} cm en promedio" + (", casi siempre porque el río subió más que lo calculado" if x["bias"] < -x["error"] / 2 else "")
              + f" ({x['days']} días probados, hasta el {fecha(a['to'])}). Por eso ensanchamos el margen. ")
        if z["range_this_flood"] is not None:
            s += f"Aun así, en esta crecida el río cayó en ese margen, a 7 días, {z['range_this_flood']} de cada 100 veces. "
    v = (z["like_1983"] or {}).get("30") if z["measured"] else None
    if v and v["pct"] is not None and v["pct"] < 70 and v["bias"] < 0:
        s += f"Lo peor fue 1982/83, con El Niño fuerte y el Paraguay alto como ahora: a 30 días acertó {v['pct'] // 10} de cada 10 veces, y el río quedó más alto que lo calculado. "
    return s + "Son pocas crecidas grandes: el porcentaje puede estar corrido unos 10 puntos."


def aprende(c):
    """Qué hace la cuenta que aprende sola, en palabras: qué miró, cómo se probó y de dónde sale cada dato. None si la ciudad no tiene cuenta."""
    f = c["fall"]
    if not f or f["stable"]:
        return None
    z, a = f["certainty"], f["certainty"]["learned"]
    ref = "clorinda" if f["borrowed"] else c["id"]
    mod = REGLAS["modelo"][ref]
    otros = [PUERTOS[p] for p in dict.fromkeys(mod["puertos"] + mod["niveles"] + (mod["paraguay"] if a["paraguay"] else []))]
    miro = (f"La computadora miró {exacto(a['days'])} días de {a['seasons']} temporadas desde {a['from']}, con el río en {CIUDADES[ref]} a menos de {num(mod['aprende_rio_alto_m'] if a['only_high'] else REGLAS['probado_desde_m_bajo_evacuacion']).rstrip('0').rstrip(',')} m de la marca de evacuación, o más alto. "
            "De ahí aprendió qué hizo el río en los días siguientes. ")
    solo = "Hoy usa solo lo que aprendió de días así, con el río alto: en la prueba erró menos. " if a["only_high"] else ""
    x = ((z["this_flood"] or {}).get("tests") or {}).get("7")
    ahora = f"; en esta crecida, por {x['error']} cm" if x and x["error"] > z["error_cm"]["7"] else ""
    probo = (f"Después la probamos en temporadas que no había visto, y sin decirle cuánta lluvia venía. A 7 días le erró por {z['error_cm']['7']} cm en promedio{ahora}. "
             "No aprende todos los días: la rehacemos una vez por año, después de la crecida. Lo que nunca vio, como un río más alto que todos los años medidos, lo puede calcular mal.")
    return {"text": miro + solo + probo,
            "steps": [f"Mira cuánto cambió el río en {CIUDADES[ref]} en los últimos 14 días" + (f", y también {'en ' + lista(otros)}." if not a["fallback"] else ". Hoy no usa los puertos vecinos, porque falta alguna lectura."),
                      f"Suma la lluvia que cayó en los afluentes en los últimos {60 if a['fallback'] else 120} días y la que falta caer: el pronóstico hasta el día {REGLAS['pronostico_dias']}, y después la normal del mes.",
                      "Agrega cuánto marca El Niño.",
                      *([f"De {mod['caudales'][0]} a {mod['caudales'][-1]} días promedia dos cálculos: el de siempre y otro que mira además cuánta agua traen los ríos de Brasil que van a Itaipú."] if a["flows"] else []),
                      f"Multiplica cada dato por el peso que aprendió y suma todo. El resultado es cuánto cambiaría el río a {lista([str(k) for k in REGLAS['dias_de_la_cuenta'] if k <= REGLAS['horizonte_maximo_dias']])} días. Entre esos días va una línea."],
            "sources": [["Altura de los ríos, una por día desde " + ("2006" if ref == "formosa" else "1981"), "ina_a5"], *([["Altura del Paraguay más arriba, una por día desde 1981", "dmh"]] if a["paraguay"] else []), *([["Caudales de los ríos de Brasil, uno por día desde 2000", "ons"]] if a["flows"] else []), ["Lluvia que ya cayó, por satélite, desde 1981", "nasa_power"], ["Lluvia de los últimos días y la prevista", "open_meteo"], ["Índice de El Niño", "noaa"]]}


def por_que_baja(i, S, s, cuenca):
    """Por qué bajaría, en tres frases cortas. Solo si las dos cuentas coinciden (acuerdo.py)."""
    if not s:
        return None
    hoy, k, camino = s["from"], REGLAS["acuerdo"]["dias"], s["paths"]["normal"]
    x = acuerdo.bloque(i, S, hoy, camino[0], camino)
    if not x:
        return None
    menos = []
    for q, n in (("q_itaipu_out", "de Itaipú"), ("q_andresito", "del Iguazú")):
        u, d = m.ultimo(S.get(q)), m.delta(S.get(q), 168)
        if u and d is not None and d <= -0.03 * (u[1] - d):
            menos.append(n)
    py = m.delta(S.get("h_clorinda"), 168) if i != "itati" and S.get("h_clorinda") else None
    doble = cuenca.sendas(i, lluvia_x=2)
    mas = round((doble["paths"]["normal"][k] - camino[k]) * 100) if doble else 0
    x["why"] = [t for t in (
        f"▼ Viene menos agua {' y '.join(menos) or 'por el Paraná'}.",
        "▲ El Paraguay sigue creciendo: hace que baje más lento." if (py or 0) > 0.05 else None,
        f"▲ Si llueve el doble de lo previsto, ese día estaría unos {mas} cm más alto." if mas >= 5 else None) if t]
    return x


def metros(v):
    return f"{v:.1f}".replace(".", ",").replace(",0", "")


def del_al(pts):
    """El tramo que ya no es pronóstico, con su principio y su fin."""
    x = [p["date"] for p in pts if not p["forecast"]]
    return entre(x[0], x[-1]) if x else "después"


def puede_pasar(c, otros, rio, nino):
    """Días 17 a 30: tres casos, la chance de que casi no baje y lo que hizo el río en los El Niño fuertes. Sin altura exacta ni fecha única."""
    x = c["fall"]["month"]
    s = "La lluvia de esos días no se puede prever: esto ya no es un pronóstico. "
    casos = {q: metros(x[q]) for q in ("poca", "normal", "mucha")}
    if casos["poca"] == casos["normal"] == casos["mucha"]:
        s += f"Al día 30 el río estaría cerca de {casos['normal']} m, llueva poco, lo normal o mucho: la diferencia se notaría recién después. "
    elif casos["normal"] == casos["mucha"]:
        s += f"Al día 30, si llueve poco, el río estaría cerca de {casos['poca']} m; si llueve lo normal o mucho, cerca de {casos['normal']} m. "
    elif casos["normal"] == casos["poca"]:
        s += f"Al día 30, si llueve poco o lo normal, el río estaría cerca de {casos['normal']} m; si llueve mucho, cerca de {casos['mucha']} m. "
    else:
        s += f"Al día 30, si llueve poco, el río estaría cerca de {casos['poca']} m; si llueve lo normal, cerca de {casos['normal']} m; si llueve mucho, cerca de {casos['mucha']} m. "
    s += f"Por lo que la cuenta suele errar, puede ser desde {metros(x['low_m'])} hasta {metros(x['high_m'])} m. "
    if x["stays"] is not None:
        s += f"La chance de que no baje ni medio metro es de {de_cada_10(x['stays'])}. "
        e = x["stays_strong"]
        if nino and e and e["seasons"] >= 4 and e["happened"] >= e["said"] + 10:
            s += f"Ojo: en los {e['seasons']} El Niño fuertes pasó más seguido, unas {round(e['happened'] / 10)} de cada 10 veces. "
    altos = [y for y in otros["strong"] if y["level_m"] >= otros["evac_m"] and y["d30_cm"] is not None]
    if altos:
        s += f"En los El Niño fuertes que ya tenían el río sobre evacuación a esta fecha, 30 días después estaba así en {CIUDADES[rio]}: " + "; ".join(f"{y['year']}, {abs(y['d30_cm'])} cm más {'alto' if y['d30_cm'] > 0 else 'bajo'}" for y in altos) + "."
    return s


def por_fecha(f):
    """La primera fecha en que la chance de haber bajado llega a 8 de cada 10. Antes de eso no se dice: no sirve para decidir."""
    s, desde = [], REGLAS["frase"]["segura_desde"]
    for k, que in (("minus_1m", "un metro"), ("below_evac", "de la marca de evacuación")):
        x = next((x for x in (f[k] or {}).get("chances") or [] if x["of_10"] >= desde), None)
        if x:
            s.append(f"Para el {fecha(x['date'])} ya habría bajado {que}: {de_cada_10(x['of_10'])} veces.")
    return " ".join(s) or None


def curva(c, por_id, S, base):
    """Bloques para la curva de una ciudad. El primero es el resumen."""
    i, f, pts = c["id"], c["fall"], c["own"]["points"]
    if not f or not c["observed"]:
        return []
    B = lambda t, x, k="estimacion": {"title": t, "text": " ".join(x.split()), "kind": k}  # noqa: E731
    if f.get("stable"):
        return [B("En resumen", f"Para Posadas no calculamos una crecida ni una bajada: está sobre el lago de Yacyretá y la altura la maneja la represa. {f['lake']['now']} {f['lake']['month']}", "api")]
    pa, llega = i in PARANA, {u["node"] for u in c["upstream"]}  # solo se nombra como causa un río que llega a esta ciudad
    g, h0 = base["groups"], c["observed"][-1]["level_m"]
    d7 = m.delta(S.get("h_" + i), 168)
    dpy = m.delta(S.get("h_clorinda"), 168) if S.get("h_clorinda") else None
    dy, ty = _cambio_q(S.get("q_yacyreta_out"), "Yacyretá")
    py = "paraguay_medio" if pa else "paraguay_arriba"  # el Tebicuary desemboca más abajo que Formosa, Clorinda y Asunción
    propio = g["parana_medio" if pa else py]
    py_alto = por_id["clorinda"]["status"] in ("evacuacion", "record")
    falta, t = f["peak"]["level_m"] - h0, tramos(pts[:REGLAS["pronostico_dias"]], f["peak"]["to"])

    # ---- resumen: qué pasa, por qué frena, cómo baja
    sube_por = []
    if pa and "clorinda" in llega and (dpy or 0) > 0.05:
        sube_por.append(f"el Paraguay sigue creciendo ({cm(dpy)} en 7 días)")
    if "yacyreta" in llega and (dy or 0) > 0:
        sube_por.append("Yacyretá suelta más agua que hace 7 días")
    if not pa and propio["ratio"] and propio["ratio"] >= REGLAS["lluvia_comparada"]["mucha"]:
        sube_por.append(f"en la cuenca media del Paraguay llovieron {propio['mm']} mm desde el {fecha(propio['from'])}, contra {propio['normal_mm']} normales")
    porq = f", porque {lista(sube_por)}" if sube_por else ""
    bajando = f["peak"]["falling"]
    evac = base["compare"]["corrientes" if pa else "clorinda"]["evac_m"]
    tranquilo = por_id[i]["status"] == "normal" and m.ultimo(S["h_corrientes" if pa else "h_clorinda"])[1] < evac - 1
    if falta >= 0.03:
        s = f"El río puede crecer unos {cm(falta)} más{porq}."
    elif bajando:
        s = f"El río ya está bajando: {cm(d7)} en 7 días."
    elif tranquilo:
        quieto = d7 is not None and abs(d7) < REGLAS["texto_bajando_m"]
        s = "El río está quieto y lejos de la marca de evacuación." if quieto else f"El río subió {cm(d7)} en 7 días, pero está lejos de la marca de evacuación." if d7 is not None else "El río está lejos de la marca de evacuación."
    else:
        s = f"El río está cerca de su punto más alto{porq}."
    sigue = "Seguiría bajando" if bajando else "Podría bajar un poco" if " quieto " in s else "Debería frenar"
    if pa and dy is not None and dy < 0:
        s += f" {sigue} porque {ty}, y esa agua es la que llega acá en {' a '.join(map(str, llegada('yacyreta', i, (m.ultimo(S.get('h_corrientes')) or (0, None))[1])))} días."
    elif not pa and propio["next"] and propio["next"]["ratio"] is not None and propio["next"]["ratio"] <= REGLAS["lluvia_comparada"]["poca"]:
        s += f" {sigue} porque para los próximos días se espera menos lluvia que lo normal en sus afluentes."
    if t:
        s += f" E{entre(t[0]['from'], t[0]['to'])[1:]} {_vel(t[0])}."
        dicho = False  # el motivo se dice una sola vez
        for ant, x in zip(t, t[1:]):
            lento = [] if dicho else [x for x, si in (("el Paraguay sigue muy alto y se vacía despacio", py_alto and (not pa or "clorinda" in llega)), ("en un año de El Niño suele seguir lloviendo", base["nino"]["active"])) if si]
            s += f" E{entre(x['from'], x['to'])[1:]} {_vel(x)}" + (", porque " + ", y además ".join(lento) if lento and x["cm_day"] > ant["cm_day"] else "") + "."
            dicho = dicho or bool(lento) and x["cm_day"] > ant["cm_day"]
    ciego = (f.get("evidence") or {}).get("number_ok") is False  # la cuenta no es confiable acá: ni cuánto falta, ni fechas, ni alturas
    if ciego:
        s = f"El río {'subió' if d7 > 0 else 'bajó'} {cm(d7)} en 7 días{porq}. No sabemos hasta dónde llegaría ni qué día empezaría a bajar: en esta crecida nuestra cuenta se viene pasando." if d7 else "No sabemos hasta dónde llegaría el río ni qué día empezaría a bajar."
    s += "" if tranquilo or ciego else plazo(f["below_evac"] or f["minus_1m"], bool(f["below_evac"]))
    rio = "corrientes" if pa else "clorinda"
    out = [B("En resumen", s)] + ([] if ciego else [B(f"Lo que puede pasar {del_al(pts)}", puede_pasar(c, base["compare"][rio], rio, base["nino"]["active"]))])

    # ---- detalle
    if pa:
        if ty:
            _, ti = _cambio_q(S.get("q_itaipu_out"), "Itaipú")
            out.append(B("Lo que llega por el Paraná", ty + ". " + (f"Más arriba, {ti}. " if ti else "") + lluvia_temporada(g["parana_medio"], G["parana_medio"]), "mixto"))
        if i != "itati" and dpy is not None:
            out.append(B("Lo que llega por el Paraguay", f"En Clorinda {'subió' if dpy > 0 else 'bajó'} {cm(dpy)} en 7 días. " + lluvia_temporada(g["paraguay_medio"], G["paraguay_medio"]), "mixto"))
    else:
        t0 = f"En 7 días {'subió' if d7 > 0 else 'bajó'} {cm(d7)}. " if d7 is not None else ""
        out.append(B("Por qué está tan alto" if por_id[i]["status"] in ("evacuacion", "record") else "Lo que trae el río", t0 + lluvia_temporada(g[py], G[py])
                     + (f" En el Pantanal, más arriba, llovió {contra_normal(g['pantanal']['ratio'])}: el agua viene sobre todo de los afluentes de abajo." if (g["pantanal"]["ratio"] or 9) < REGLAS["lluvia_comparada"]["mucha"] <= (g[py]["ratio"] or 0) else ""), "mixto"))
    p = lluvia_prevista([(k, g[k]) for k in (("parana_medio", py) if pa and i != "itati" else ("parana_medio",) if pa else (py, "pantanal"))])
    if p:
        out.append(B("Lo que falta caer", p))
    raro = [x for x in base["rain_doubt"] if i in next(y["reaches"] for y in base["tributaries"] if y["name"] == x["name"])]
    if raro:
        x = max(raro, key=lambda x: x["satellite_mm"] - x["model_mm"])
        out.append(B("Un dato de lluvia dudoso", f"El {fecha(x['date'])}, en {x['name']}, la NASA marca {x['satellite_mm']} mm y Open-Meteo {x['model_mm']}. No sabemos cuál es el bueno. Usamos el de la NASA, como en todos los años probados.", "mixto"))
    if x := por_fecha(f):
        out.append(B("Para cuándo ya habría bajado", x))
    n = base["nino"]["days_1m"]
    a, b = n[rio + "_con"], n[rio + "_sin"]
    s = f"Con El Niño, bajar el primer metro llevó {a['median']} días (la mitad de las veces fue menos y la mitad más, en {a['n']} crecidas). Sin El Niño llevó {b['median']} días, en {b['n']} crecidas."
    if c["id"] not in ("corrientes", "clorinda"):
        s += f" Son datos de {CIUDADES[rio]}, el puerto cercano con más años medidos."
    out.append(B("Qué dice la historia", s))
    out.append(B("Cuánto creerle", cuanto_creerle(c)))
    out.append(B("Cómo aprende la cuenta", aprende(c)["text"]))
    return out


def rio_arriba(c, por_id, S):
    """Una explicación corta de lo que viene por el río."""
    sube, baja = [], []
    for u in c["upstream"]:
        n = por_id[u["node"]]
        s = S.get({"itaipu": "q_itaipu_out", "yacyreta": "q_yacyreta_out", "iguazu": "q_andresito"}.get(n["id"], "h_" + n["id"]))
        d, v = (m.delta(s, 72), m.ultimo(s)) if s else (None, None)
        if d is None or not v:
            continue
        lim = 0.05 if n["type"] == "gauge" and n["id"] != "iguazu" else 0.03 * v[1]
        nom = {"itaipu": "Itaipú", "yacyreta": "Yacyretá", "iguazu": "el Iguazú", "clorinda": "el Paraguay en Clorinda", "asuncion": "el Paraguay en Asunción"}[n["id"]]
        q = f"{nom} ({'+' if d > 0 else '−'}{cm(d) if lim == 0.05 else miles(d) + ' m³/s'})"
        (sube if d > lim else baja if d < -lim else []).append(q)
    if not sube and not baja:
        return None
    t = "En los últimos 3 días " + "; ".join(x for x in (f"creció {lista(sube)}" if len(sube) == 1 else f"crecieron {lista(sube)}" if sube else "", f"bajó {lista(baja)}" if len(baja) == 1 else f"bajaron {lista(baja)}" if baja else "") if x) + "."
    if c["id"] == "posadas":
        t += " En Posadas puede no notarse, porque la altura la maneja la represa Yacyretá."
    elif sube and baja:
        t += f" Son dos empujes contrarios: por eso en {c['name']} el río cambia de a poco."
    elif baja:
        t += f" Cuando esa agua llegue a {c['name']}, el río debería aflojar."
    else:
        t += f" Cuando esa agua llegue a {c['name']}, el río debería seguir creciendo."
    return t


def lluvias(c, filas, control=None):
    f = [r for r in filas if r["lag_by_city"].get(c["id"]) and r["last5_mm"] is not None]
    lejos, local = [r for r in f if not r["local"]], [r for r in f if r["local"]]
    out = []
    if lejos:
        x = max(lejos, key=lambda r: r["last5_mm"])
        a, b = x["lag_by_city"][c["id"]]
        s = (f"De las cuencas que le mandan agua a {c['name']}, donde más llovió en los últimos 5 días fue: {x['name']}, {round(x['last5_mm'])} mm." if len(lejos) > 1 else f"En la {x['name']} llovieron {round(x['last5_mm'])} mm en los últimos 5 días.") + f" Esa agua tarda {round(a / 24)} a {round(b / 24)} días en llegar a {c['name']}" + (", así que lo que cayó recién todavía no se ve en el río." if a >= 5 * 24 else ": una parte ya puede haber llegado y otra todavía viene en camino.")
        y = [r for r in lejos if r["next3_mm"] is not None]
        if y:
            z = max(y, key=lambda r: r["next3_mm"])
            s += (f" En los próximos 3 días, de esas cuencas, lo más fuerte se espera en: {z['name']}, {round(z['next3_mm'])} mm." if len(y) > 1 else f" En los próximos 3 días se esperan {round(z['next3_mm'])} mm más.") if z["next3_mm"] >= 10 else " En los próximos 3 días se espera poca lluvia en todas estas cuencas."
        out.append(s)
    if local and local[0]["next3_mm"] is not None:
        out.append(f"En la ciudad cayeron {round(local[0]['last5_mm'])} mm en 5 días, pero esa lluvia no hace crecer el río: llena las calles y los desagües. Se esperan {round(local[0]['next3_mm'])} mm en 3 días"
                   + (", y con el río alto esa agua sale más despacio." if local[0]["next3_mm"] >= 20 else "."))
        x = ((control or {}).get("zones", {}).get(local[0]["id"]) or {}).get("3")
        if x and x["agree"] is False:  # un solo número escondería que hay dudas
            out.append(f"Es el promedio de dos servicios. No todos coinciden: dan entre {min(x['mm'].values())} y {max(x['mm'].values())} mm para esos 3 días." if len(x["best_by"]) == 2 else
                       f"Los servicios del tiempo no coinciden: dan entre {min(x['mm'].values())} y {max(x['mm'].values())} mm para esos 3 días.")
    return " ".join(out) or None


def represas(por_id, S, tabla):
    s = []
    for k, n in (("q_itaipu_out", "Itaipú"), ("q_yacyreta_out", "Yacyretá")):
        _, t = _cambio_q(S.get(k), n)
        if t:
            s.append(t + ".")
    y = {f["key"]: f["value"] for f in por_id["yacyreta"]["technical"]}
    if y.get("q_in") and y.get("q_out") and abs(y["q_in"] - y["q_out"]) < 0.05 * y["q_out"]:
        s.append("En Yacyretá sale casi lo mismo que entra: la represa no está guardando agua ni agregando.")
    v = {f["key"]: f["value"] for f in por_id["itaipu"]["technical"]}.get("q_spill")
    if v:
        s.append(f"Itaipú tiene el vertedero abierto ({miles(v)} m³/s) porque le llega más agua que la que pueden usar las turbinas.")
    q = [x for x in tabla if x["flow_d7_m3s"] and x["contribution"] in ("más", "menos")]
    for k, verbo in (("menos", "traen menos agua"), ("más", "traen más agua")):
        xs = [x["name"] for x in q if x["contribution"] == k]
        if xs:
            s.append(f"Comparado con hace una semana, {verbo}: {lista(xs)}.")
    return " ".join(s) or None


def afluentes(c, base, imp):
    """Por qué crece o baja, mirando los afluentes."""
    pa, g = c["id"] in PARANA, base["groups"]
    py, s = "paraguay_medio" if pa else "paraguay_arriba", []
    for k in ([] if c["id"] == "posadas" else [py]) + (["parana_medio"] if pa else []):
        if c["id"] == "itati" and k == py:
            continue
        s.append(lluvia_temporada(g[k], G[k]))
    if not pa and g["pantanal"]["ratio"] and g["pantanal"]["ratio"] < g[py]["ratio"]:
        s.append(f"El Pantanal, en cambio, viene con lluvia {contra_normal(g['pantanal']['ratio']).replace('más que lo', 'mayor a la').replace('menos que lo', 'menor a la').replace('parecido a lo', 'parecida a la')}.")
    t = [x for x in base["tributaries"] if c["id"] in x["reaches"]]
    for k, frase in (("más", "En estos días vienen creciendo"), ("menos", "En estos días vienen aflojando")):
        xs = [x["name"] for x in sorted(t, key=lambda x: -(x["next7"] or {"mm": 0})["mm"]) if x["contribution"] == k]
        if xs:
            s.append(f"{frase}: {'; '.join(xs)}.")
    f, o = c["fall"], c["observed"]
    d7 = m.delta({"points": [[p["date"], p["level_m"]] for p in o]}, 168) if o else None
    sube = bool(f and not f["stable"] and not f["peak"]["falling"] and ((d7 or 0) >= REGLAS["texto_bajando_m"] or f["peak"]["level_m"] - o[-1]["level_m"] >= 0.03))
    return " ".join(s) + impacto(c, base, imp, sube)


def nino(n):
    if not n["active"]:
        return f"El índice de El Niño está en {str(n['oni']).replace('.', ',')}: por debajo de {str(REGLAS['el_nino']['umbral_oni']).replace('.', ',')}, no hay El Niño."
    o = lambda v: f"{v:.1f}".replace(".", ",")  # noqa: E731
    s = f"Este El Niño marca {o(n['oni'])} grados por encima de lo normal en {n['season']}."
    if n["rank"] == 1:
        s += f" Es el más alto para esa época desde {n['since']}. " + "Antes: " + lista([f"{o(p['oni'])} en {p['year']}" for p in n["previous"]]) + "."
    s += " El Niño trae más lluvia a esta zona, sobre todo hasta el otoño."
    return s




def dias_nino(n, rio):
    """Cuando los datos de este río contradicen la idea general. No se inventa la causa."""
    a, b = n["days_1m"][rio + "_con"]["median"], n["days_1m"][rio + "_sin"]["median"]
    return (f"Ojo: con más lluvia uno esperaría que con El Niño el río tarde más en bajar, pero en {CIUDADES[rio]} pasó al revés: {a} días contra {b}. "
            "No sabemos por qué, y no quiere decir que esta vez baje rápido.") if a < b else None


def comparacion(x, rio):
    """Este El Niño contra los otros, con números."""
    a, p = x["now"], next((f for f in x["strong"] if f["year"] == x["closest"]), None)
    c, g = CIUDADES[rio], x["slope"]["group"]
    if a["level_m"] is None:
        return None
    s = []
    if p:
        d = a["rain"][g] - p["rain"][g]
        dh = a["level_m"] - p["level_m"]
        s.append(f"El año más parecido es {p['year']}. A esta fecha habían caído {p['rain'][g]} mm en {G[g].split(' (')[0]}; ahora cayeron {a['rain'][g]}" + (f": {abs(d)} mm {'más' if d > 0 else 'menos'}." if abs(d) >= 5 else ", casi lo mismo."))
        s.append(f"El río en {c} está {cm(dh)} más {'alto' if dh > 0 else 'bajo'} que ese día.")
        if p["d30_cm"] is not None:
            s.append(f"Aquella vez, 30 días después estaba {cm(p['d30_cm'] / 100)} más {'alto' if p['d30_cm'] > 0 else 'bajo'}, y pasó {p['days_over']} de los 180 días siguientes sobre evacuación" + (", sumando las veces que bajó de esa marca y la volvió a pasar." if p["days_to_evac"] and p["days_over"] >= p["days_to_evac"] else "."))
        if d >= 0 and dh > 0.1:
            s.append("Ahora hay más agua que entonces: podría pasar tantos días sobre evacuación como aquella vez, o más.")
        if p["d30_cm"] is not None:
            s.append("Esto no es otra fecha para bajar de la marca: acá sumamos todos los días sobre evacuación de un solo año. El cuadro «Qué pasará» estima cuándo bajaría de esa marca por primera vez, y después el río puede volver a pasarla.")
    q = x["slope"]
    if q["corr"] >= 0.5:
        s.append(f"Mirando {q['years']} años, cada 100 mm más de lluvia en esa cuenca vinieron con un río unos {q['cm_per_100mm']} cm más alto a esta fecha.")
    w = x["without"]
    s.append(f"Sin El Niño, a esta fecha el río está en promedio en {str(w['level_m']).replace('.', ',')} m y pasa {w['days_over']} días sobre evacuación en los seis meses siguientes.")
    return " ".join(s)
