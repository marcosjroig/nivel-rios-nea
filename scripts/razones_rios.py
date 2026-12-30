"""¿Los ríos traerían menos agua para la fecha de la conclusión? Python puro, sin red. Lo medido y los pesos salen de data/razones.json (scripts/medir_razones.py).

Una causa solo vale si su agua llega a tiempo: se compara lo que ESTÁ LLEGANDO hoy a Corrientes desde cada lugar con lo que ESTARÍA LLEGANDO dentro de 'days_ahead' días,
con los días de viaje medidos (data/contraprueba.json). Yacyretá, Itaipú e Iguazú son en parte la misma agua: sus porcentajes no se suman, ni se multiplican, ni se promedian.
"""
from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

import contraprueba as cp

ARCHIVO = Path(__file__).resolve().parent.parent / "data" / "razones.json"
SERIES = {"yacyreta": "q_yacyreta_out", "itaipu": "q_itaipu_out", "itaipu_in": "q_itaipu_in", "iguazu": "q_af_iguazu", "porto_primavera": "q_af_porto_primavera", "paranapanema": "q_af_paranapanema",
          "ivai": "q_ivai", "piquiri": "q_piquiri", "ivinhema": "q_ivinhema", "amambai": "q_amambai", "iguatemi": "q_iguatemi", "h_concepcion": "h_concepcion", "h_clorinda": "h_clorinda", "h_asuncion": "h_asuncion", "h_formosa": "h_formosa"}


def el_mas_bajo(x, minimo=5):
    """El número que se muestra: el más bajo de los medidos. Esta crecida cuenta desde 'minimo' días."""
    e = x.get("this_flood") or {}
    return min([x["others"]["pct"], x["others"]["pct_seasons"], *([e["pct"]] if e.get("days", 0) >= minimo else [])])


def de_un_rio(s, hoy, c):
    """{'now_m3s', 'change_m3s', 'state'}: state 'baja' (cumple lo medido), 'no_se_sabe', o None si falta un dato. Todos los caudales, del día anterior o antes."""
    ahora, cambio = cp.viaje(s, c["series"], hoy, c["arrives"]), cp.lineal(s, hoy, c)
    if ahora is None or cambio is None:
        return None
    w = c["when"]
    return {"now_m3s": round(ahora), "change_m3s": round(cambio), "state": "baja" if ahora > w["from_m3s"] and cambio <= -w["drop_pct"] / 100 * ahora else "no_se_sabe"}


def del_paraguay(s, hoy, ciudad, w):
    """¿Subió rise_cm o más en 7 días en la ciudad, y en Concepción ya baja drop_cm o más desde su máximo de 14 días?"""
    h, c = s["h_" + ciudad], s["h_concepcion"]
    a, b, x = h.get(hoy), h.get(hoy - timedelta(days=7)), [c.get(hoy - timedelta(days=k)) for k in range(15)]
    if None in (a, b, x[0], x[1]):
        return None
    sube, baja = round(100 * (a - b)), round(100 * (max(v for v in x if v is not None) - x[0]))
    return {"rise_cm": sube, "upstream_drop_cm": baja, "state": "sube_menos" if sube >= w["rise_cm"] and baja >= w["drop_cm"] and x[0] < x[1] else "no_se_sabe"}


def causas(series, hoy, conf=None):
    """{causa: lo de hoy + 'pct' y lo medido}. Las del Paraguay, por ciudad: 'paraguay_clorinda'… Falta la que no tiene datos."""
    d, s, out = conf or json.loads(ARCHIVO.read_text("utf-8")), cp.lecturas(series, SERIES), {}
    for k, c in d["causes"].items():
        for ciudad in c.get("cities") or [None]:
            x, m = (del_paraguay(s, hoy, ciudad, c["when"]), c["cities"][ciudad]) if ciudad else (de_un_rio(s, hoy, c), c)
            if x:
                m = m if x["state"] != "no_se_sabe" else m.get("unclear")
                out[f"{k}_{ciudad}" if ciudad else k] = {**x, "pct": el_mas_bajo(m) if m else None, "measured": m and {q: m.get(q) for q in ("others", "this_flood", "without_condition")}}
    return out
