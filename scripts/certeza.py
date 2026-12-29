"""Cuánto acierta cada número que se muestra. Lee data/certeza.json (scripts/medir_certeza.py) y lo aplica al día de hoy.

"80 % seguro" quiere decir: en los años probados, 80 de cada 100 veces la realidad cayó dentro de lo que se muestra.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from reglas import REGLAS

MEDIDA = json.loads((Path(__file__).resolve().parent.parent / "data" / "certeza.json").read_text("utf-8"))["rivers"]
R = REGLAS["certeza"]
SIN = {"alto": "sin %: nunca se midió un río tan alto acá", "bajo": "sin %: con el río tan bajo no lo probamos", "vecino": "sin %: acá faltan años medidos para probarlo"}


def redondo(pct):
    return max(R["redondeo_pct"], min(R["maximo_pct"], R["redondeo_pct"] * round(pct / R["redondeo_pct"])))


class Certeza:
    def __init__(self, ciudad, cuenta, h0, hoy: date, paraguay_alto):
        x, h = MEDIDA[ciudad][cuenta], h0
        self.motivo = "alto" if h > x["highest_m"] else "bajo" if h < x["evac_m"] - REGLAS["probado_desde_m_bajo_evacuacion"] else None
        self.alto, sit = x["highest_m"], "sobre" if h >= x["evac_m"] else "cerca" if h >= x["evac_m"] - 1 else "resto"
        self.s = x["situations"][sit]
        self.casos = [self.s["certainty"]] + ([self.s["apart"]["high_paraguay"]] if paraguay_alto and "high_paraguay" in self.s["apart"] else [])
        self.margen = {int(k): v for k, v in self.s["margin_cm"].items()}
        self.ahora = x.get("this_flood")
        if self.ahora and (self.ahora["season"] != hoy.year + (hoy.month >= 7) or sit == "resto"):
            self.ahora = None
        self.hoy = self.s["apart"].get("this_flood") if self.ahora else None
        if self.ahora:  # el margen nunca es más angosto que lo que la cuenta erró en esta misma crecida
            self.margen = {k: [min(a, b[0]), max(c, b[1])] for k, (a, c) in self.margen.items() for b in [self.ahora["margin_cm"][str(k)]]}

    def borde(self, d):
        """Margen en metros para el día d: (hacia abajo, hacia arriba)."""
        t = {0: [0, 0], **self.margen}
        a, b = max(k for k in t if k <= d), min(k for k in t if k >= d)
        return tuple((t[a][i] + (t[b][i] - t[a][i]) * ((d - a) / (b - a) if b > a else 0)) / 100 for i in (0, 1))

    def pct(self, *camino):
        """% medido, redondeado: el menor entre todos los años, los días con el Paraguay alto y esta crecida. None si no se puede medir."""
        v = []
        for c in self.casos + [self.hoy]:
            propio = c is self.hoy
            for k in camino:
                c = (c or {}).get(k)
            if c and (c["days"] >= R["dias_minimos_esta_crecida"] if propio else c["seasons"] >= R["temporadas_para_mostrar"] and not self.motivo):
                v.append((c["pct"], propio))
        if self.motivo:  # sin años parecidos, solo vale lo que ya se comprobó en esta crecida
            v = v if self.motivo == "alto" else []
        return redondo(min(v)[0]) if v else None

    def altura(self, d):
        ks = sorted(self.margen)
        v = [self.pct("levels", str(k)) for k in {max((k for k in ks if k <= d), default=ks[0]), min(k for k in ks if k >= d)}]
        return None if None in v else min(v)

    def sin(self):
        """Por qué no hay % y, si se puede, cuánto viene acertando la altura en esta crecida."""
        p = self.pct("levels", "7")
        return SIN[self.motivo] + (f". A 7 días acertó {round(p / 10) or 'menos de 1'} de cada 10 veces en esta crecida" if p else "")

    def fecha(self, clave, k):
        """Lo que se dice al lado de una fecha."""
        if self.motivo:
            return None, self.sin()
        if k["late"] and (p := self.pct(clave, "between")):
            return p, f"{p} % seguro"
        dia = k["mid"] and f"{int(k['mid'][8:])}/{int(k['mid'][5:7])}"
        p, q = self.pct(clave, "not_before") if k["early"] else None, self.pct(clave, "by_mid") if k["mid"] else None
        if not p:
            return None, "sin %: pasó muy pocas veces para medirlo"
        return p, f"{p} % seguro de que no es antes" + (f". En {round(q / 10)} de cada 10 casos ya había bajado para el {dia}" if q else "")
