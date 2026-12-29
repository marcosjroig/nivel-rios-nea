"""El Alto Paraná (Brasil): de dónde viene el agua que entra a Itaipú, y qué hacer si un dato de Brasil falta o no cierra.

Python puro, sin red. Usa las mismas funciones que la contraprueba (dudar, deducir, viaje). Los números salen de data/alto_parana.json, que escribe scripts/medir_alto_parana.py.
Reglas en REGLAS.md, "El Alto Paraná"; medición en docs/METODO.md.

Lo que devuelve bloque(), y queda en estado["basin"]["upper_parana"]. Es None si falta algún dato y no se puede deducir: la página sigue sin ese bloque.
{
  "date": "2026-12-28",                        día del agua que entra a Itaipú (el último que publicó la ONS)
  "inflow":  {"m3s": 25364, "margin_m3s": …, "measured": true},   lo que entra según la represa. measured false: la represa no lo dio y es la suma de los ríos
  "sum":     {"m3s": …, "margin_m3s": …},      lo que da la suma de los ríos con su viaje. margin: 8 de cada 10 veces cae dentro
  "closes": true,                               false: se separan más que lo habitual
  "parts": [{"id": "porto_primavera" | "paranapanema" | "ivai" | "piquiri" | "sur_mato_grosso" | "sin_medir", "name", "m3s", "days": [2, 5], "measured": true, "deduced": false}],
                                                de más a menos. "sin_medir" sale de los ríos vecinos: measured false
  "coming": {"days": 7, "itaipu_m3s": …, "margin_m3s": …, "change_m3s": …} o null    lo que soltaría Itaipú dentro de 7 días según los ríos de arriba
  "doubtful": [ igual que en basin.balance: {"id", "name", "date", "reason", "published_m3s", "deduced_m3s", "margin_m3s", "text"} ],
  "text": "…", "detail": "…"
}
"""
from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

import contraprueba as cp

ARCHIVO = Path(__file__).resolve().parent.parent / "data" / "alto_parana.json"
NOMBRE = {"itaipu": "Itaipú", "itaipu_in": "la entrada de Itaipú", "porto_primavera": "Porto Primavera", "paranapanema": "el Paranapanema (represa Rosana)", "ivai": "el Ivaí", "piquiri": "el Piquirí"}
PARTE = {"porto_primavera": "Paraná de más arriba (represa Porto Primavera)", "paranapanema": "Río Paranapanema", "ivai": "Río Ivaí", "piquiri": "Río Piquirí",
         "sur_mato_grosso": "Ríos de Mato Grosso do Sul (Ivinhema, Amambai e Iguatemi)", "sin_medir": "Arroyos y ríos sin medir"}
SERIES = {"itaipu": "q_itaipu_out", "itaipu_in": "q_itaipu_in", "yacyreta": "q_yacyreta_out", "h_iguazu": "h_iguazu", **{k: "q_af_" + k for k in ("porto_primavera", "paranapanema", "paranaiba", "grande", "tiete", "iguazu")},
          **{k: "q_" + k for k in ("ivai", "piquiri", "ivinhema", "amambai", "iguatemi")}}
VIAJA = {"porto_primavera": "arriba", "paranapanema": "arriba", "ivai": "ivai", "piquiri": "piquiri", "sur": "sur"}


def leer(series):
    s = cp.lecturas(series, SERIES)
    a, b, c = s["ivinhema"], s["amambai"], s["iguatemi"]
    s["sur"] = {d: a[d] + b[d] + c[d] for d in a if d in b and d in c}
    return s


def limpiar(s, hoy, c):
    """(series con lo dudoso cambiado por lo deducido, dudas, {quién: días deducidos}). Va del día más viejo al más nuevo: lo de ayer ya está limpio cuando se mira hoy."""
    limpio, dudas, ded_de = {k: dict(v) for k, v in s.items()}, [], {}
    for k in range(c["check_days"], -1, -1):
        dia = hoy - timedelta(days=k)
        for q in c["deduce"]:
            motivo = cp.dudar(limpio, q, dia, c)
            if motivo:
                pub = limpio[q].pop(dia, None)
                ded, mar = cp.deducir(limpio, q, dia, c)
                if ded is not None:
                    limpio[q][dia] = ded
                    ded_de.setdefault(q, set()).add(dia)
                if k < c["report_days"]:
                    dudas.append((q, dia, motivo, pub, ded, mar))
    return limpio, dudas, ded_de


def suma(s, dia, c):
    """Lo que llega a Itaipú ese día según cada río, con su viaje. None si falta alguno."""
    ayer = [s[k].get(dia - timedelta(days=1)) for k in VIAJA]
    if None in ayer:
        return None
    nivel = "high" if sum(ayer) >= c["travel"]["high_from_m3s"] else "low"
    p = {k: cp.viaje(s, k, dia, c["travel"][nivel][v]) for k, v in VIAJA.items()}
    if None in p.values():
        return None
    u = c["unmeasured"][nivel]
    p["sin_medir"] = max(0.0, u["intercept"] + sum(a * p[k] for a, k in zip(u["coef"], u["features"])))
    return nivel, p


def dias_de_viaje(pesos):
    """[primer día, día en que ya llegó el 80 %]."""
    ac = 0
    for k in sorted(pesos, key=int):
        ac += pesos[k]
        if ac >= .8:
            return [int(min(pesos, key=int)), int(k)]
    return [int(min(pesos, key=int)), int(max(pesos, key=int))]


def bloque(series, conf=None):
    c = conf or json.loads(ARCHIVO.read_text("utf-8"))
    s = leer(series)
    if not s["porto_primavera"] or not s["ivai"] or not s["itaipu"]:
        return None
    hoy = max(max(s[k]) for k in ("itaipu", "porto_primavera"))  # el último día que publicó la ONS
    limpio, dudas, ded_de = limpiar(s, hoy, c)
    r = suma(limpio, hoy, c)
    if r is None:
        return None
    nivel, p = r
    tot = sum(p.values())
    mar = c["error"][nivel] * tot
    entra, medido = limpio["itaipu_in"].get(hoy), hoy not in ded_de.get("itaipu_in", ())
    if entra is None:
        entra, medido = tot, False
    cierra = not medido or abs(tot - entra) <= 1.5 * mar  # con 1,5 veces el margen queda afuera 1 de cada 10 días
    p["sur_mato_grosso"] = p.pop("sur")
    clave = lambda k: {"sur_mato_grosso": "sur", "sin_medir": "sur"}.get(k, k)  # noqa: E731
    dias = lambda k: dias_de_viaje(c["travel"][nivel][VIAJA[clave(k)]])  # noqa: E731
    usa = lambda k: any(hoy - timedelta(days=int(j)) in ded_de.get(clave(k), ()) for j in c["travel"][nivel][VIAJA[clave(k)]])  # noqa: E731
    partes = [{"id": k, "name": PARTE[k], "m3s": cp.redondo(v), "days": dias(k), "measured": k != "sin_medir", "deduced": k != "sin_medir" and usa(k)} for k, v in sorted(p.items(), key=lambda x: -x[1])]
    a, viene = c["ahead"], None
    cambio, hoy_sale = cp.lineal(limpio, hoy, a), limpio["itaipu"].get(hoy)
    if cambio is not None and hoy_sale is not None:
        v = hoy_sale + cambio
        viene = {"days": a["days"], "itaipu_m3s": cp.redondo(v), "margin_m3s": cp.redondo(a["margin_rel"][nivel] * v), "change_m3s": cp.redondo(cambio)}
    n = cp._n
    mayor = partes[0]
    texto = f"A Itaipú entran unos {n(entra)} m³ de agua por segundo{'' if medido else ' (deducido, no medido)'}. Lo que más pesa: {mayor['name']}, unos {n(mayor['m3s'])} m³/s." if mayor["id"] != "sin_medir" else f"A Itaipú entran unos {n(entra)} m³ de agua por segundo."
    if viene:
        d = viene["change_m3s"]
        texto += f" En {a['days']} días Itaipú soltaría unos {n(viene['itaipu_m3s'])} m³/s ({n(viene['margin_m3s'])} más o menos)" + (f", {n(d)} {'más' if d > 0 else 'menos'} que ahora." if abs(d) > viene["margin_m3s"] / 2 else ", parecido a ahora.")
    detalle = f"Se suma lo que pasó por cada río hace los días que tarda en llegar. Da {n(tot)} m³/s, {n(mar)} más o menos." + ("" if cierra else f" Itaipú publicó {n(entra)}: se separan más que otras veces, así que alguno de los datos puede estar mal.")
    detalle += " El cálculo a 7 días supone que las represas siguen trabajando como otras veces: si cambian las compuertas, cambia."
    return {"date": hoy.isoformat(), "inflow": {"m3s": cp.redondo(entra), "margin_m3s": cp.redondo(c["error"][nivel] * entra), "measured": medido}, "sum": {"m3s": cp.redondo(tot), "margin_m3s": cp.redondo(mar)}, "closes": cierra,
            "parts": partes, "coming": viene, "doubtful": [{"id": q, "name": NOMBRE[q], "date": d.isoformat(), "reason": mo, "published_m3s": None if x is None else round(x), "deduced_m3s": None if y is None else cp.redondo(y),
                                                           "margin_m3s": None if y is None else cp.redondo(z), "text": cp._duda(q, d, mo, x, y, z, NOMBRE)} for q, d, mo, x, y, z in dudas],
            "text": texto, "detail": detalle}


def seguro(series):
    """Para estado.py: un error de este bloque nunca frena la página."""
    try:
        return bloque(series)
    except Exception as e:
        print(f"Alto Paraná: no se pudo calcular ({type(e).__name__}: {e})")
        return None


if __name__ == "__main__":
    ins = json.loads((ARCHIVO.parent / "insumos.json").read_text("utf-8"))
    print(json.dumps(bloque(ins["series"]), ensure_ascii=False, indent=1))
