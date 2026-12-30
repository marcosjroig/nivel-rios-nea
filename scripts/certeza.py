"""Cuánto acierta cada número que se muestra. Lee data/certeza.json (scripts/medir_certeza.py) y lo aplica al día de hoy.

"80 % seguro" quiere decir: en los años probados, 80 de cada 100 veces la realidad cayó dentro de lo que se muestra.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import fechas
from reglas import REGLAS

MEDIDA = json.loads((Path(__file__).resolve().parent.parent / "data" / "certeza.json").read_text("utf-8"))["rivers"]
TOPE = json.loads((Path(__file__).resolve().parent.parent / "data" / "tope.json").read_text("utf-8"))["rivers"]
ARCHIVO_PRUEBA = Path(__file__).resolve().parent.parent / "data" / "prueba_1998.json"
R = REGLAS["certeza"]
SIN = {"alto": "sin %: en los años que probamos, el río nunca estuvo tan alto", "bajo": "sin %: con el río tan bajo no lo probamos", "vecino": "sin %: todavía no medimos cuánto acierta acá"}


def redondo(pct):
    return max(R["redondeo_pct"], min(R["maximo_pct"], R["redondeo_pct"] * int(pct // R["redondeo_pct"])))


def parte(tabla, x):
    """Qué parte de los errores medidos es menor o igual que x. tabla: 21 valores, del más chico al más grande, cada uno 5 % más."""
    n = len(tabla) - 1
    if x < tabla[0] or x >= tabla[-1]:
        return float(x >= tabla[-1])
    j = max(i for i in range(n) if tabla[i] <= x)
    return (j + (x - tabla[j]) / (tabla[j + 1] - tabla[j])) / n


def decimos(p):
    """De cada 10, siempre para abajo."""
    return min(9, int(p * 10 + 1e-6))


def de_cada_10(n):
    return f"{n} de cada 10" if n else "menos de 1 de cada 10"


def rango_en_esta_crecida(ciudad):
    """De cada 100 veces, cuántas cayó el río en el rango a 7 días en esta crecida (scripts/medir_1998.py). None si no se midió."""
    try:
        x = json.loads(ARCHIVO_PRUEBA.read_text("utf-8"))["cities"][ciudad]["groups"]["this_flood"]["typical"]["7"]
        return x["in_range_pct"] if x["days"] >= R["dias_minimos_esta_crecida"] else None
    except (OSError, KeyError, TypeError, ValueError):
        return None


class Certeza:
    def __init__(self, ciudad, cuenta, h0, hoy: date, paraguay_alto, nino_fuerte=False):
        self.ciudad, self.cuenta, self.h0, self.nino_fuerte = ciudad, cuenta, h0, nino_fuerte
        x, h = MEDIDA[ciudad][cuenta], h0
        self.motivo = "alto" if h > x["highest_m"] else "bajo" if h < x["evac_m"] - REGLAS["probado_desde_m_bajo_evacuacion"] else None
        self.alto, sit = x["highest_m"], "sobre" if h >= x["evac_m"] else "cerca" if h >= x["evac_m"] - 1 else "resto"
        self.situacion = sit
        self.s, self.grupo = x["situations"][sit], "resto" if sit == "resto" else "alto"
        self.errores = fechas.errores(ciudad, cuenta, self.grupo)
        self.casos = [self.s["certainty"]] + ([self.s["apart"]["high_paraguay"]] if paraguay_alto and "high_paraguay" in self.s["apart"] else [])
        self.paraguay_alto, self.chance = paraguay_alto, x["chance"]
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

    def tope(self):
        """Centímetros que se le suman a la altura más alta de la curva para que no la pase 8 de cada 10 veces o más. None si no se puede decir (REGLAS.md)."""
        x = TOPE[self.ciudad][self.cuenta][self.situacion]
        e = x["this_flood"] if self.ahora else None
        if self.motivo or x["extra_cm"] is None or x["seasons"] < R["temporadas_minimas"] or x["extra_cm"] > R["tope_maximo_cm"] or (e and e["closed"] < R["dias_minimos_esta_crecida"]):
            return None
        return x["extra_cm"]

    def altura(self, d):
        ks = sorted(self.margen)
        v = [self.pct("levels", str(k)) for k in {max((k for k in ks if k <= d), default=ks[0]), min(k for k in ks if k >= d)}]
        return None if None in v else min(v)

    def sin(self):
        """Por qué no hay % y, si se puede, cuánto viene acertando la altura en esta crecida."""
        p = self.pct("levels", "7")
        return SIN[self.motivo] + (f". A 7 días acertó {p // 10 or 'menos de 1'} de cada 10 veces en esta crecida" if p else "")

    def chances(self, camino, d0, nivel):
        """Chance, por día, de que el río ya haya pasado para abajo de 'nivel' (fechas.py). d0: día del punto más alto de la curva 'camino'."""
        return fechas.chances(camino, d0, nivel, self.errores)

    def fecha_estimada(self, clave, hoy, ch, dias):
        """El campo 'estimate' de una tarjeta, o None con el río tan bajo que no se probó. dias: lo que dio fechas.estimar."""
        if self.motivo == "bajo":
            return None
        sin = None if not self.motivo else "no hay con qué comprobarla: " + ("el río está más alto que lo probado" if self.h0 > self.alto else "se copia del puerto vecino")
        return fechas.bloque(hoy, ch, dias, fechas.acierto(self.ciudad, self.cuenta, self.grupo, clave, self.paraguay_alto, self.nino_fuerte), sin)

    def se_puede(self, clave, n=None):
        """La chance se muestra solo si se probó en bastantes temporadas y lo que dijo se pareció a lo que pasó (REGLAS.md).
        n: si se da, mira solo las veces que dijo parecido a n de cada 10."""
        g = self.chance[clave]["groups"]
        g = g.values() if n is None else [g["1-3" if n <= 3 else "4-6" if n <= 6 else "7-9"]]
        return not self.motivo and all(x and x["seasons"] >= R["temporadas_minimas"] and abs(x["said"] - x["happened"]) <= R["desvio_maximo_de_la_chance_pct"] for x in g)

    def queda(self, h0, h30):
        """Chance, de 0 a 9 de cada 10, de que en 30 días el río no haya bajado ni medio metro."""
        n = decimos(1 - parte(self.s["error_30_cm"], 100 * (h0 - REGLAS["casi_no_baja_m"] - h30)))
        return n if self.se_puede("stays", n) else None

    def fecha(self, clave, k):
        """Lo que se dice al lado de una fecha."""
        if self.motivo:
            return None, SIN[self.motivo]
        if k["late"]:
            p = self.pct(clave, "between")
            return p, f"{p} % seguro" if p else "sin %: pasó muy pocas veces para medirlo"
        return None, f"chance en 30 días: {de_cada_10(k['chance'])}" if k["chance"] is not None else "sin %: pasó muy pocas veces para medirlo"
