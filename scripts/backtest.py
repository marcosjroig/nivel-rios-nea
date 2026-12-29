#!/usr/bin/env python3
"""Prueba la estimación de la bajada con crecidas pasadas: para cada una usa solo las OTRAS."""
import json
from pathlib import Path

from bajada import con_peso, cuantil, dias_hasta, escalar, parecidas

datos = json.loads((Path(__file__).resolve().parent.parent / "data/crecidas.json").read_text("utf-8"))
for rio, r in datos["rivers"].items():
    err, dentro = [], 0
    for e in r["events"]:
        baja = round((r["evac_m"] - e["peak_m"]) * 100)
        if baja > -30:
            continue
        real = min(271, dias_hasta(e["cm"], baja))
        ds = [min(271, dias_hasta(escalar(x, e["peak_m"], r["usual_m"]), baja)) for x in con_peso(parecidas([x for x in r["events"] if x is not e], e["peak_m"]), e["nino"])]
        lo, med, hi = (cuantil(ds, p) for p in (0.2, 0.5, 0.8))
        err.append(abs(med - real))
        dentro += lo - 0.5 <= real <= hi + 0.5
        print(f"{rio:11} {e['peak_date']} pico {e['peak_m']:.2f} {'Niño' if e['nino'] else '    '}  real {'>270' if real > 270 else real:>4} días   estimado {med:.0f} ({lo:.0f} a {hi:.0f})")
    print(f"{rio}: {len(err)} crecidas, error típico {cuantil(err, 0.5):.0f} días, dentro del rango {dentro}/{len(err)}\n")
