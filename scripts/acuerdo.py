"""¿Coinciden las dos cuentas en que el río va a bajar? Una es la de la altura (cuenca.py). La otra es la contra-verifica mirando para adelante:
el agua que ya salió de Itaipú y del Iguazú y todavía no llegó a Corrientes. Lo medido está en data/acuerdo.json (scripts/medir_acuerdo.py)."""
from __future__ import annotations

import json
from datetime import timedelta
from pathlib import Path

import contraprueba
import motor as m
from reglas import REGLAS

ARCHIVO = Path(__file__).resolve().parent.parent / "data" / "acuerdo.json"
R = REGLAS["acuerdo"]
SERIES = {"itaipu": "q_itaipu_out", "iguazu": "q_af_iguazu"}


def cambio_del_agua(S, hoy, dias):
    """m³/s que cambiaría lo que llega del Paraná a Corrientes dentro de 'dias', si río arriba quedara como en la última lectura. None si falta un dato."""
    pesos, total = json.loads(contraprueba.ARCHIVO.read_text("utf-8"))["travel"], 0
    for n, clave in SERIES.items():
        q = {t[:10]: v for t, v in (S.get(clave) or {}).get("points", [])}
        if not q or (hoy - m.parse_t(max(q)).date()).days > R["dato_maximo_dias"]:
            return None
        fin = max(q)

        def en(atras):
            d = hoy - timedelta(days=atras)
            return next((q[x] for x in (min((d - timedelta(days=j)).isoformat(), fin) for j in range(4)) if x in q), None)
        for viaje, p in pesos[n]["high"].items():
            a, b = en(int(viaje) - dias), en(int(viaje))
            if a is None or b is None:
                return None
            total += p * (a - b)
    return round(total)


def bloque(ciudad, S, hoy, h0, camino):
    """Lo que se muestra, o None si no coinciden o si en otros años no se cumplió bastante. camino: altura calculada por día, desde hoy (el lugar 0)."""
    x, k = json.loads(ARCHIVO.read_text("utf-8"))["rivers"].get(ciudad), R["dias"]
    if not x or h0 < x["from_m"] or len(camino) <= k:
        return None
    dq = cambio_del_agua(S, hoy, k)
    esta = [x["this_flood"]["pct"]] if x["this_flood"]["days"] >= REGLAS["certeza"]["dias_minimos_esta_crecida"] else []
    n = min([x["both"]["pct"] or 0, x["both"]["pct_seasons"] or 0, *esta]) // 10
    if dq is None or dq >= 0 or camino[k] > h0 - R["baja_cm"] / 100 or n < REGLAS["frase"]["segura_desde"] or x["both"]["seasons"] < REGLAS["certeza"]["temporadas_para_mostrar"]:
        return None
    n = min(n, 9)
    return {"date": (hoy + timedelta(days=k)).isoformat(), "of_10": n, "flow_change_m3s": round(dq / 100) * 100,
            "sure": f"Acertó {n} de cada 10 veces: las dos cuentas coinciden"}
