"""Pestaña "Resumen de situación": explica en palabras comunes qué pasa, por qué, qué puede venir y qué hacer.

Todo sale de los datos del momento. Si un dato falta, esa frase no se escribe.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

import motor as m
from contraprueba import dia_fuerte, llegada, serie_paraguay
from certeza import de_cada_10
from reglas import REGLAS

MITADES = {0.5: "medio metro", 1.0: "un metro", 1.5: "un metro y medio", 2.0: "dos metros", 2.5: "dos metros y medio",
           3.0: "tres metros", 3.5: "tres metros y medio", 4.0: "cuatro metros", 4.5: "cuatro metros y medio", 5.0: "cinco metros"}
CIUDADES = {"itati": "Itatí", "paso_patria": "Paso de la Patria", "corrientes": "Corrientes", "posadas": "Posadas",
            "formosa": "Formosa", "clorinda": "Clorinda", "asuncion": "Asunción"}


def en_palabras(metros):
    """1,48 -> 'casi un metro y medio'."""
    v = abs(metros)
    if v < 0.4:
        return f"{round(v * 100)} cm"
    r = min(5.0, max(0.5, round(v * 2) / 2))
    if v < r - 0.18 and r > 0.5:
        r -= 0.5
    return ("casi " if v < r - 0.03 else "más de " if v > r + 0.03 else "") + MITADES[r]


def miles(v):
    return f"{round(abs(v), -2):,.0f}".replace(",", ".")


def dia(iso):
    d = datetime.fromisoformat(iso)
    return f"{d.day}/{d.month}"


def dias(a, b):
    """'Entre el 27 y el 28/12', sin repetir el mes."""
    return f"Entre el {a.day if a.month == b.month else f'{a.day}/{a.month}'} y el {b.day}/{b.month}"


def ritmo(cm):
    c = abs(cm)
    return "muy despacio" if c <= 4 else "de a poco" if c <= 9 else "rápido" if c <= 25 else "muy rápido"


def _marcha(serie):
    if not serie:
        return ""
    t, d, sem = "", m.delta(serie, 24), m.delta(serie, 168)
    if d is not None:
        cm, u = round(d * 100), m.ultimo(serie)[0].astimezone(m.ART)  # con fechas y no "desde ayer": la lectura puede ser de hace dos días
        t = f" {dias(u - timedelta(days=1), u)} " + ("casi no cambió." if abs(cm) < 2 else f"{'subió' if cm > 0 else 'bajó'} {abs(cm)} cm: venía {'creciendo' if cm > 0 else 'bajando'} {ritmo(cm)}.")
    if sem is not None and abs(sem) >= 0.1:
        t += f" En una semana {'subió' if sem > 0 else 'bajó'} {en_palabras(sem)}."
    return t


def _hacer(estado, arg=True):
    tel = f" Defensa Civil atiende en el {REGLAS['emergencias']['Argentina']['telefono']}." if arg else f" En Paraguay, el teléfono de emergencias es el {REGLAS['emergencias']['Paraguay']['telefono']}."
    if estado in ("evacuacion", "record"):
        return ("Si vivís cerca de la costa o en una zona baja, prepará hoy un bolso con documentos, remedios, agua y cargador, y arreglá a dónde irías. "
                "No cruces calles con agua, ni a pie ni en auto: puede haber pozos, alcantarillas abiertas o cables con corriente. "
                "Si te piden que salgas, salí enseguida." + tel)
    if estado == "alerta":
        return "Todavía no hace falta irse. Subí a un lugar alto lo que se pueda mojar, tené los documentos a mano y mirá el río todos los días." + tel
    return "No hay nada urgente que hacer. Mirá cómo viene el agua de río arriba, que es lo que avisa con días de anticipación."


ORGANISMOS = {"INA": "el INA", "ONS": "la ONS de Brasil", "ANA": "la ANA de Brasil", "DMH": "la DMH de Paraguay", "NASA": "la NASA", "Open-Meteo": "Open-Meteo"}


def aviso_fallas(registro):
    """Aviso de arriba: solo si falló una fuente que entra en la cuenta. Dice cuál, y de cuándo es el dato que se usa."""
    out = []
    for org, nombre in ORGANISMOS.items():
        f = [r for r in registro or [] if not r["ok"] and r.get("used") and r["org"] == org]
        if not f:
            continue
        que = ", ".join(r["what"] for r in f[:2]) + (f" y {len(f) - 2} datos más" if len(f) > 2 else "")
        a, b = (g((r["last"] for r in f if r["last"]), default=None) for g in (min, max))
        out.append(f"No respondió {nombre}: {que}. " + ("No hay un dato anterior." if not a else f"Usamos el último dato válido, del {dia(a)}." if a == b else f"Usamos los últimos datos válidos, del {dia(a)} al {dia(b)}."))
    return " ".join(out) or None


MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()


def fecha(iso):
    d = datetime.fromisoformat(iso)
    return f"{d.day} de {MESES[d.month - 1]}"


def entre(a, b):
    """'entre el 6 y el 12 de enero', sin repetir el mes."""
    x, y = datetime.fromisoformat(a), datetime.fromisoformat(b)
    return f"entre el {x.day if (x.year, x.month) == (y.year, y.month) else fecha(a)} y el {fecha(b)}"


def ya_baja(serie, falta):
    """El río ya está bajando: perdió unos cm en 7 días y la cuenta no espera otra suba."""
    return (m.delta(serie, 168) or 0) <= -REGLAS["texto_bajando_m"] and falta < 0.03


def punto_alto(puntos, hoy, h0, nivel, oficial=None, ciudad=None, bajando=False):
    """Cuándo está cerca del punto más alto y cuándo empieza a bajar, leído de la misma curva que se dibuja.
    Lo usan las tarjetas y los textos. from/to: el tramo 'meseta'. falls: primer día de 'bajada', y la fecha oficial si es posterior."""
    fin = next((p["date"] for p in puntos if p["phase"] == "bajada"), None)
    llano = ([hoy] if nivel - h0 <= 0.10 else []) + [p["date"] for p in puntos if p["phase"] == "meseta" and (not fin or p["date"] < fin)]
    if bajando or not llano:
        llano = [hoy]
    return {"from": llano[0], "to": llano[-1], "level_m": nivel, "falling": bajando,
            "falls": None if bajando or not fin else [fin, max(fin, oficial or fin)], "official_city": ciudad}


def segura(e):
    """¿La fecha estimada se cumplió 8 de cada 10 veces o más?"""
    return bool(e and e["date"] and re.match(r"acertó ([89]|10) ", e["sure"]))


def plazo(k, evac):
    """Cuándo bajaría de la marca de evacuación (o habría bajado un metro): la fecha estimada siempre con su rango. Si es poco segura, se dice."""
    que, e, n = "Bajaría de la marca de evacuación" if evac else "Habría bajado un metro", k["estimate"], k["chance"]
    if not segura(e):  # lo poco seguro no se escribe (REGLAS.md, sección 2)
        return ""
    if k["when"] == "rango":
        return f" {que} {entre(k['early'], k['late'])}. Lo que decide es cuánto llueva."
    if e and e["date"]:
        s = f" {que} hacia el {fecha(e['date'])}: " + (entre(e["from"], e["to"]) if e["to"] else f"como pronto el {fecha(e['from'])}, y puede tardar más de cuatro meses")
        return s + (f". La chance de que pase en los próximos 30 días es de {de_cada_10(n)}." if n is not None else ". Es una estimación poco segura." if "no hay con qué" in e["sure"] or "poco segura" in e["sure"] else ".")
    if e:
        return f" En más de la mitad de los caminos que simulamos {'sigue sobre la marca de evacuación' if evac else 'no baja un metro'} hasta después del {fecha(e['from'])}, aunque no hay cómo asegurarlo."
    return " Todavía no se puede estimar cuándo."


def cuando_baja(b, evac, hoy):
    p = b["peak"]
    f = p["falls"]
    if p["falling"]:
        t = "El río ya está bajando."
    elif p["from"] <= hoy:
        t = "El río ya está cerca de su punto más alto."
        if f and f[0] < f[1]:
            t += f" Empezaría a bajar entre el {fecha(f[0])}, según nuestra cuenta, y el {fecha(f[1])}, según lo que espera el INA en {CIUDADES[p['official_city']]}."
        elif p["to"] > hoy:
            t += f" Seguiría así {entre(hoy, p['to'])}, y después empezaría a bajar."
        else:
            t += " Empezaría a bajar en los próximos días."
    elif p["from"] == p["to"]:
        t = "Llegaría a su punto más alto en los próximos días, y después empezaría a bajar."
    else:
        t = f"Estaría cerca de su punto más alto {entre(p['from'], p['to'])}"
        t += ", y después empezaría a bajar." if not f or f[0] == f[1] else "."
        if f and f[0] < f[1]:
            t += f" Empezaría a bajar entre el {fecha(f[0])}, según nuestra cuenta, y el {fecha(f[1])}, según lo que espera el INA en {CIUDADES[p['official_city']]}."
    k = b["below_evac"] if evac else b["minus_1m"]
    if not k:
        return t
    if evac and k["when"] == "no" and b["minus_1m"]["when"] != "no" and b["minus_1m"]["estimate"]:
        t += plazo(b["minus_1m"], False)
    return t + plazo(k, bool(evac))


def lago(serie, habitual):
    """Posadas, con lo medido: cuánto está sobre su altura habitual y cuánto se movió en las últimas 31 lecturas (las que dibuja la curva)."""
    u = m.ultimo(serie)
    if not u:
        return None
    c2 = lambda v: f"{v:.2f}".replace(".", ",")  # noqa: E731
    d, ps = u[1] - habitual, serie["points"][-31:]
    hoy = f"El lago está {'en' if abs(d) < REGLAS['texto_bajando_m'] else f'{round(abs(d) * 100)} cm por ' + ('encima' if d > 0 else 'debajo') + ' de'} su altura habitual ({c2(habitual)} m)."
    a, b = min(v for _, v in ps), max(v for _, v in ps)
    mes = f"Entre el {dia(ps[0][0])} y el {dia(ps[-1][0])} se movió {round((b - a) * 100)} cm: estuvo entre {c2(a)} y {c2(b)} m." if len(ps) > 7 else ""
    return {"now": hoy, "month": mes}


def explicar(n, nodos, ciudades, S, cal):
    i, h, q = n["id"], n["main"]["level_m"], n["main"]["flow_m3s"]
    B = lambda titulo, texto, kind=None: {"title": titulo, "text": " ".join(texto.split()), "kind": kind}  # noqa: E731
    yac, ita, py = S.get("q_yacyreta_out"), S.get("q_itaipu_out"), S.get("h_clorinda")
    dy, di, dpy = (m.delta(x, 24) if x else None for x in (yac, ita, py))
    hc = (m.ultimo(S.get("h_corrientes")) or (0, None))[1]  # con el río alto el agua tarda más
    pico = dia_fuerte(hc) - (i == "itati")
    out = []
    if (h is None if n["type"] == "gauge" else q is None and n["type"] != "confluence"):
        return [B("Qué está pasando", "Ahora no tenemos una lectura de este punto. Cuando la fuente vuelva a publicar, aparece acá.")]

    # ------------------------------------------------ represas y confluencia
    if n["type"] == "dam":
        p50 = dict(map(tuple, cal["quantiles"]["q_itaipu_out" if i == "itaipu" else "q_yacyreta_out"]))[50]
        serie, veces = (ita if i == "itaipu" else yac), q / p50
        out.append(B("Qué está pasando", f"{n['name'].replace('Represa ', '')} está soltando agua como para llenar unas {round(q / 2500)} piletas olímpicas por segundo. "
                     + (f"Es casi {round(veces)} veces lo de un día común." if veces > 1.6 else "Es parecido a un día común.")
                     + (f" Pero el día anterior soltaba {'más' if n['trend'] == 'baja' else 'menos'}: venía {'aflojando' if n['trend'] == 'baja' else 'aumentando'}." if n["trend"] in ("sube", "baja") else "")))
        if i == "itaipu":
            out.append(B("Por qué", "Toda el agua que cae en esa parte de Brasil baja hacia la represa. Las turbinas usan solo una parte. El resto pasa por el vertedero, que es la compuerta grande. "
                         "La represa no fabrica agua: deja pasar la que le llega, y guarda muy poca."))
            out.append(B("A quién le llega", "A Posadas y a Yacyretá en 1 a 2 días. A Corrientes en {} a {} días. A Formosa y Clorinda no les llega: están sobre otro río, el Paraguay.".format(*llegada("itaipu", "corrientes", hc))))
        else:
            r = n["hydrology_balance"]["residual_m3s"]
            out.append(B("Por qué", "Yacyretá recibe casi toda su agua de Itaipú y del Iguazú"
                         + (f", más unos {miles(r)} m³/s de lluvias y arroyos de Misiones y Paraguay" if r and r > 500 else "") + ". Casi todo lo que entra, sale: su lago es chico para una crecida como esta."))
            out.append(B("A quién le llega", "A Itatí en {} a {} días. A Paso de la Patria en {} a {}. A Corrientes en {} a {}.".format(*(x for c in ("itati", "paso_patria", "corrientes") for x in llegada("yacyreta", c, hc)))
                         + (" Como ahora suelta menos, en esos días el Paraná debería empujar menos ahí." if n["trend"] == "baja" else " Como ahora suelta más, en esos días el Paraná debería empujar más ahí." if n["trend"] == "sube" else ""), "estimacion"))
        return out
    if n["type"] == "confluence":
        yq, pq = m.ultimo(yac), m.ultimo(serie_paraguay(S))
        parte = f" De cada 10 litros que llegan acá, unos {round(10 * yq[1] / (yq[1] + pq[1]))} vienen por el Paraná y el resto por el Paraguay." if yq and pq else ""
        out.append(B("Qué está pasando", "Acá el Paraguay se mete en el Paraná, un poco antes de la ciudad de Corrientes." + parte))
        out.append(B("Por qué importa", "Es como dos avenidas llenas que se juntan en una sola. Cuando las dos vienen cargadas, se traban entre sí: el agua se frena, sube y tarda más en irse. "
                     "Por eso el río puede seguir alto en Corrientes aunque las represas ya suelten menos."))
        return out

    # ------------------------------------------------ puertos
    ev = next((f["value"] for f in n["technical"] if f["key"] == "evac"), None)
    pct = next((f["value"] for f in n["technical"] if f["key"] == "pct"), None)
    serie, c = S.get("h_" + i), ciudades.get(i)
    if n["status"] == "record":
        t = "El río está en el punto más alto que se haya medido acá." + (f" Está {en_palabras(h - ev)} por encima de la marca en la que se recomienda evacuar las zonas bajas." if ev is not None else "")
    elif ev is not None:
        d = h - ev
        t = (f"El río está muy alto: {en_palabras(d)} por encima de la marca en la que se recomienda evacuar las zonas bajas." if d > 1 else
             f"El río ya pasó la marca en la que se recomienda evacuar las zonas bajas, por {en_palabras(d)}." if d >= 0 else
             f"El río está {en_palabras(d)} por debajo de la marca de evacuación.")
        if pct and pct >= 99 and i != "iguazu":
            t += " En los últimos 20 años, 99 de cada 100 días estuvo más bajo."
    else:
        t = c["fall"]["lake"]["now"] if i == "posadas" else f"El río está en {h:.2f} m.".replace(".", ",", 1)
    if i == "posadas" and ev:  # primero el lago contra lo habitual; después la marca
        t = c["fall"]["lake"]["now"] + " " + t
    out.append(B("Qué está pasando", t + _marcha(serie)))

    # por qué
    hace = lambda s, a, b: (lambda x, y: None if None in (x, y) else x - y)(*(m.valor_en(s, m.ultimo(serie)[0] - timedelta(days=k)) for k in (a, b))) if s and serie else None  # noqa: E731
    empuje = hace(yac, pico, pico + 3)
    par = (f" El Paraguay también creció ({round((dpy or 0) * 100)} cm en un día), y al juntarse los ríos frena la salida del Paraná." if (dpy or 0) > 0.02 else "")
    if i in ("corrientes", "paso_patria", "itati"):
        if empuje is None:
            t = "El agua que llega viene sobre todo de lo que soltó Yacyretá hace unos días."
        elif empuje > 300:
            t = f"Está llegando ahora el agua que Yacyretá soltó hace unos {pico} días, cuando había abierto más."
        elif empuje < -300:
            t = f"El agua que llega ahora salió de Yacyretá hace unos {pico} días, cuando ya soltaba un poco menos."
        else:
            t = "Yacyretá viene soltando mucha agua, y tarda unos días en llegar hasta acá."
        t += par if i != "itati" else ""
    elif i == "posadas":
        t = "Posadas está sobre el lago de la represa Yacyretá. Ahí la altura la decide más la represa, abriendo o cerrando, que la cantidad de agua que trae el río. Por eso no siempre sube y baja junto con el Paraná."
    elif i == "iguazu":
        mucha = q and q / dict(map(tuple, cal["quantiles"]["q_andresito"]))[50] > 1.3
        t = ("El Iguazú viene con más agua que lo habitual." if mucha else "El Iguazú en sí está tranquilo, con agua como en un día común. Lo que lo mantiene alto en el puerto es el Paraná: "
             "Itaipú suelta tanta agua que le tapa la salida al Iguazú y lo hace subir en la desembocadura.")
    elif i == "asuncion":
        t = "El agua llega de las lluvias del norte del Paraguay y del Pantanal. Es un río muy lento y ancho: se llena despacio y también se vacía despacio."
    else:
        arriba = "Asunción" if i == "clorinda" else "Clorinda y Asunción"
        sube = [x for x in ("clorinda", "asuncion") if x != i and nodos[x]["trend"] == "sube"]
        t = f"El agua baja por el río Paraguay desde el norte. Lo que pasa en {arriba} llega acá en 1 a 3 días" + (f", y en {' y '.join(CIUDADES[x] for x in sube)} el río subió en el último día medido." if sube else ".")
        t += " Además, el Paraná viene alto y frena la salida del Paraguay, como un embudo tapado. Las represas de Itaipú y Yacyretá no mandan agua para acá."
    out.append(B("Por qué", t))
    if n.get("drainage", {}).get("status", "").startswith("reflujo"):
        out.append(B("Ojo con las alcantarillas", f"El río ya está más alto que las bocas de tormenta de {n['drainage']['place']}. Por eso puede salir agua a la calle por ahí, aunque el río no pase por encima de la Costanera. Si además llueve fuerte, esa agua no tiene por dónde irse."))

    # cuándo baja
    b = (c or {}).get("fall")
    if b and b.get("stable"):
        out.append(B("Qué puede pasar", "Para Posadas no calculamos una crecida ni una bajada: la altura del lago la maneja la represa. " + b["lake"]["month"]))
    elif b:
        ciego = (b.get("evidence") or {}).get("number_ok") is False
        t = "No sabemos qué día empezaría a bajar acá: en esta crecida nuestra cuenta se viene pasando." if ciego else cuando_baja(b, ev, m.ultimo(serie)[0].date().isoformat())
        if i in ("corrientes", "paso_patria") and nodos["clorinda"]["status"] == "evacuacion":
            t += " Ojo: el Paraguay viene muy crecido y seguiría largando agua durante semanas: eso puede hacer más lenta la bajada."
        out.append(B("Cuándo baja", t, "estimacion"))
        t = ("De una cuenta que mira cuánto cambió el río acá y en los puertos cercanos, la lluvia que cayó y la que falta caer en los afluentes, y El Niño. "
             + ("Acá copia los cambios que se esperan en Clorinda. " if b["borrowed"] else ""))
        if b["examples"]:
            t += "Para comparar: en las crecidas más parecidas, bajar un metro llevó " + ", ".join(f"{x['days_1m']} días ({x['year']})" for x in b["examples"]) + ". "
        if b["rebound_cases"]:
            t += f"De {b['cases']} {b['basis']}, en {b['rebound_cases']} el río volvió a subir medio metro o más antes de los dos meses: puede pasar otra vez."
        out.append(B("De dónde sale esa fecha", t, "estimacion"))
    elif i == "iguazu" and di is not None:
        t = ("Itaipú ya suelta menos agua que el día anterior, así que lo esperable es que siga bajando o quede quieto." if di < -300 else "Itaipú está soltando más agua que el día anterior: puede subir en 1 a 2 días." if di > 300 else "Itaipú suelta lo mismo que el día anterior: no se esperan cambios grandes.")
        out.append(B("Qué puede pasar", t, "estimacion"))
    out.append(B("Qué hacer", _hacer(n["status"], i != "asuncion")))
    return out
