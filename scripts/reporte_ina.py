"""Lee el reporte diario del INA y lo pasa a palabras simples con reglas fijas (REGLAS.md, sección 3).
Solo usa lo que el reporte dice sobre los próximos días. Lo que no entiende con seguridad lo cita entre comillas: nunca lo interpreta."""
from __future__ import annotations

import html
import re
import unicodedata
from datetime import date, timedelta

FUTURO = r"SE PREVE|SE ESPERA|SE PROYECTA|PROXIM[OA]S? |A CONTINUACION|CONTINUARIA|PERMANECERIA|ES PROBABLE|PODRIA|POSTERIORMENTE"
MES = "ENERO FEBRERO MARZO ABRIL MAYO JUNIO JULIO AGOSTO SEPTIEMBRE OCTUBRE NOVIEMBRE DICIEMBRE".split()
NOMBRE = {"itati": "Itatí", "posadas": "Posadas"}


def plano(s):
    """Sin acentos y en mayúsculas, con el mismo largo que el original para poder cortar igual."""
    return "".join((unicodedata.normalize("NFD", c)[0].upper() or c)[:1] for c in s)


def parrafos(pagina):
    """Fecha del reporte y sus párrafos ('- El río…'), limpios de etiquetas."""
    t = re.sub(r"(?s)<(script|style).*?</\1>", " ", pagina)
    t = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"(?i)<(?:/div|/p|/li|br\s*/?)>", "\n", t))).replace("\xa0", " ")
    f = re.search(r"Fecha de actualización:\s*(\d{1,2})/(\d{1,2})/(\d{4})", t)
    if not f:
        raise ValueError("el reporte del INA no trae fecha")
    ls = [re.sub(r"\s+([,.;)])", r"\1", re.sub(r"\s+", " ", x)).strip() for x in t.split("\n")]
    return date(int(f[3]), int(f[2]), int(f[1])), [re.sub(r"^[-–•]\s*", "", x) for x in ls if re.match(r"[-–•]\s*\w", x) and len(x) > 60]


def frases(p):
    return [x.strip() for x in re.split(r"(?<=[.;])\s+(?=[A-ZÁÉÍÓÚÑ])", p) if x.strip()]


def buscar(ps, patron):
    return next((p for p in ps if re.match(patron, plano(p))), None)


def plazo(s):
    m = re.search(r"PROXIM[OA]S (\d+)(?:\s*(?:-|–|A)\s*(\d+))? DIAS", s)
    if m:
        return (f"durante {m[1]} a {m[2]} días" if m[2] else f"durante unos {m[1]} días"), int(m[2] or m[1])
    return ("en los próximos días", None) if re.search(r"CORTO PLAZO|PROXIM[OA]S DIAS|PROXIMAS HORAS", s) else ("", None)


def rumbo(s):
    """(sube, baja, pico o quieto, frase) o None si no está claro."""
    if re.search(r"\b(NO|SIN|NI|SALVO|EXCEPTO)\b", s):
        return None
    pico = bool(re.search(r"OSCILANTE EN PUNTA|CULMINACION|CULMINANDO", s))
    baja, sube = bool(re.search(r"DESCEN|DISMINU|RECESION|BAJANTE", s)), bool(re.search(r"ASCEN|REPUNTE|INCREMENT|CRECIENDO", s.replace("DESCEN", "")))
    if (sube and baja) or (pico and baja):
        return None
    if pico:
        return "pico", "quede cerca del punto más alto o suba apenas" if sube else "llegue a su punto más alto"
    if sube:
        return "sube", "suba apenas" if re.search(r"LEVE (ASCENSO|REPUNTE)", s) else "siga subiendo" if "ATENUANDOSE" in s or "CONTINU" in s else "suba"
    if baja:
        return "baja", "baje de a poco" if re.search(r"GRADUAL|LEVE|LENT", s) else "siga bajando" if "CONTINU" in s else "baje"
    return ("quieto", "se mantenga estable") if re.search(r"\bESTABLE|ESTACIONARI", s) else None


def evacuacion(s):
    """'Alta probabilidad de seguir sobre evacuación', con su plazo si el reporte lo da."""
    if not re.search(r"ALTA PROBABILIDAD DE (SOSTENER|MANTENER|CONTINUAR|PERMANECER)[^.]*EVACUACION", s):
        return None
    d = re.search(r"(PRIMERA|SEGUNDA|TERCERA|ULTIMA) DECADA DE (" + "|".join(MES) + ")", s)
    cuando = f" durante los {'primeros' if d[1] == 'PRIMERA' else 'segundos' if d[1] == 'SEGUNDA' else 'últimos'} diez días de {d[2].lower()}" if d else ""
    return f"Lo más probable es que siga sobre el nivel de evacuación{cuando}."


def cita(fs):
    if not fs:
        return None
    t = fs[0]
    for f in fs[1:]:
        if len(t) + len(f) < 320:
            t += " " + f
    return f"El INA dice: «{t if len(t) <= 420 else t[:400].rsplit(' ', 1)[0] + '…'}»"


def _fecha(s, hoy):
    m = re.search(r"CULMINACION (?:HACIA|ALREDEDOR DE|EN TORNO A)L? ?(?:EL )?(\d{1,2})/(\d{1,2})", s)
    if not m:
        return None
    try:
        f = date(hoy.year, int(m[2]), int(m[1]))
    except ValueError:
        return None
    return f if f >= hoy else date(hoy.year + 1, f.month, f.day) if (hoy - f).days > 180 else None


def corrientes(p, hoy):
    fs = []
    for i, f in enumerate(frases(p)):
        if i and re.search(r"GOYA|RECONQUISTA|LA PAZ", plano(f)) and "CORRIENTES" not in plano(f):
            break  # de acá en más habla de aguas abajo
        fs.append(f)
    fut = [f for f in fs if re.search(FUTURO, plano(f))]
    partes, extra, pico, dias = [], [], None, None
    for f in fut:
        s = plano(f)
        ev = evacuacion(s)
        if ev:
            extra.append(ev)
            s = s[:s.index("ALTA PROBABILIDAD")]
        elif "EVACUACION" in s:
            return cita(fut), None
        r, (cuando, n) = rumbo(s), plazo(s)
        if r and r[0] == "sube" and "ATENUANDOSE" in s:
            cuando = f"{cuando}, cada vez más despacio".lstrip(", ")
        if not r:
            return cita(fut), None
        partes.append(f"después {r[1]}" if partes else f"{r[1]} {cuando}".strip())
        if r[0] == "pico" and n:
            dias = n
        elif r[0] == "baja" and dias and pico is None:
            pico = hoy + timedelta(days=dias)  # "cerca del pico durante N días; después baja"
    if not partes:
        return None, None
    return " ".join([f"El INA espera que el río {', y que '.join(partes)}."] + extra), pico


def yacyreta(p):
    """Lo que entra a Yacyretá y lo que sale, cada uno con su plazo; None si no está claro."""
    fs, r = frases(p), {}
    corte = next((i for i, f in enumerate(fs) if re.search(r"\bEROGACION SE\b|\bLA EROGACION\b", plano(f))), len(fs))
    for k, grupo in (("entra", fs[:corte]), ("sale", fs[corte:])):
        fut = [f for f in grupo if re.search(FUTURO, plano(f))]
        x = next(((rumbo(plano(f)), plazo(plano(f))[0]) for f in fut if not re.search("ES PROBABLE", plano(f))), None)
        claro = x and x[0] and x[0][0] in ("sube", "baja")
        r[k] = {"mas": x[0][0] == "sube", "cuando": x[1], "sigue": "sig" in x[0][1]} if claro else None
        r[k + "_cita"] = cita(fut)
        r[k + "_repunte"] = any(re.search(r"ES PROBABLE UN (NUEVO )?REPUNTE", plano(f)) for f in fut)
    return r


def paraguay(p, hoy):
    """El párrafo mezcla Formosa y Pilcomayo en una misma frase: cada tramo entre comas va con la última ciudad nombrada."""
    fut = [f for f in frases(p) if re.search(FUTURO, plano(f)) and re.search("FORMOSA|PILCOMAYO", plano(f))]
    txt = {"formosa": "", "clorinda": ""}
    for f in fut:
        quien = ("formosa", "clorinda")
        for tramo in f.split(","):
            s = plano(tramo)
            v = tuple(c for c, n in (("formosa", "FORMOSA"), ("clorinda", "PILCOMAYO")) if n in s)
            quien = v or quien
            for c in quien:
                txt[c] += s + ","
    out, picos = {}, {}
    for c, s in txt.items():
        if not s:
            continue
        marcas = re.search(r"PROBABILIDAD[^,]*(APROXIMACION|EXCEDENCIA|SUPERA)[^,]*MARCAS? HISTORICA", s)
        f = _fecha(s.replace("INCIAR", "INICIAR"), hoy)
        s2 = re.sub(r"\([^)]*\)|\(.*$", "", s)
        r, (cuando, _) = rumbo(s2), plazo(s2)
        if not r:
            out[c] = cita(fut)
            continue
        t = f"El INA espera que el Paraguay {r[1]}" + (f" en Puerto Pilcomayo {cuando}" if c == "clorinda" else f" {cuando}").rstrip()
        t += ", cada vez más despacio" if r[0] == "sube" and "ATENUANDOSE" in s2 else ""
        out[c] = t + (", y que pueda acercarse a su récord o superarlo" if marcas else "") + "."
        if f:
            picos[c] = f.isoformat()
            out[c] += f" Dice que podría empezar a frenarse hacia el {f.day} de {MES[f.month - 1].lower()}."
    return out, picos


def leer(pagina):
    """{'at', 'cities': {ciudad: texto}, 'peak': {ciudad: fecha}}. Si no reconoce ningún párrafo, falla."""
    hoy, ps = parrafos(pagina)
    out, picos = {}, {}
    p = buscar(ps, r"(EL )?(RIO )?PARANA EN CORRIENTES")
    cor = None
    if p:
        cor, pico = corrientes(p, hoy)
        if cor:
            out["corrientes"] = cor
        if pico:
            picos["corrientes"] = pico.isoformat()
    p = buscar(ps, r"EN YACYRETA")
    if p:
        y = yacyreta(p)
        sale = f"El INA espera que Yacyretá {'siga largando' if y['sale']['sigue'] else 'largue'} {'más' if y['sale']['mas'] else 'menos'} agua {y['sale']['cuando']}".strip() + "." if y["sale"] else y["sale_cita"]
        entra = (f"El INA espera que a Yacyretá entre {'más' if y['entra']['mas'] else 'menos'} agua {y['entra']['cuando']}".strip()
                 + (", con un posible repunte por lluvias" if y["entra_repunte"] and not y["entra"]["mas"] else "") + ".") if y["entra"] else y["entra_cita"]
        for c, t in (("itati", sale), ("posadas", entra)):
            if t:
                out[c] = f"{t} El reporte no trae una previsión propia para {NOMBRE[c]}."
        if cor:
            out["paso_patria"] = (f"{sale} " if sale else "") + "En el tramo de Corrientes: " + cor[0].lower() + cor[1:]
            out["paso_patria"] = out["paso_patria"].replace("Corrientes: el INA", "Corrientes, el INA")
    p = buscar(ps, r"(EL )?RIO PARAGUAY")
    if p:
        t, f = paraguay(p, hoy)
        out.update(t)
        picos.update(f)
    if not out:
        raise ValueError("el reporte del INA cambió de forma: no se reconoció ningún río")
    return {"at": f"{hoy.isoformat()}T00:00-03:00", "source": "ina_reporte", "cities": out, "peak": picos}
