"""Motor de cálculo. Funciones puras: no tocan la red ni el disco.

Regla de oro: entre puertos distintos se comparan CAUDALES (m³/s) corridos por el
tiempo de viaje. Nunca se suman ni restan alturas de escalas distintas.
"""
from __future__ import annotations

from bisect import bisect_right
from datetime import datetime, timedelta, timezone

ART = timezone(timedelta(hours=-3))  # Argentina no cambia la hora


# ---------------------------------------------------------------- series
def parse_t(s: str) -> datetime:
    """Una fecha sola ('2026-12-28') es la lectura de las 00:00 de Argentina."""
    if len(s) == 10:
        return datetime.fromisoformat(s).replace(tzinfo=ART)
    t = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return t if t.tzinfo else t.replace(tzinfo=ART)


def ultimo(serie):
    """(momento, valor) más reciente, o None."""
    pts = (serie or {}).get("points") or []
    return max(((parse_t(t), v) for t, v in pts), default=None)


def valor_en(serie, t: datetime, tol_h: float = 12):
    """Valor más cercano a t dentro de la tolerancia, o None."""
    pts = [(abs((parse_t(a) - t).total_seconds()), v) for a, v in (serie or {}).get("points") or []]
    if not pts:
        return None
    dist, v = min(pts)
    return v if dist <= tol_h * 3600 else None


def delta(serie, horas: float):
    """Variación contra 'horas' atrás, siempre dentro de la MISMA escala."""
    u = ultimo(serie)
    if not u:
        return None
    antes = valor_en(serie, u[0] - timedelta(hours=horas), 6)
    return None if antes is None else round(u[1] - antes, 2)


# ---------------------------------------------------------------- curva altura-caudal
class CurvaHQ:
    """Curva H-Q local por tabla. Fuera de la tabla extrapola la última pendiente y lo avisa."""

    def __init__(self, tabla):
        self.h = [p[0] for p in tabla]
        self.q = [p[1] for p in tabla]
        if any(b <= a for a, b in zip(self.h, self.h[1:])) or any(b <= a for a, b in zip(self.q, self.q[1:])):
            raise ValueError("la curva H-Q tiene que ser creciente")

    @staticmethod
    def _interp(x, xs, ys):
        i = min(max(bisect_right(xs, x), 1), len(xs) - 1)
        return ys[i - 1] + (x - xs[i - 1]) * (ys[i] - ys[i - 1]) / (xs[i] - xs[i - 1])

    def caudal(self, h):
        return self._interp(h, self.h, self.q)

    def altura(self, q):
        return self._interp(q, self.q, self.h)

    def cm_por_1000(self, h):
        """Cuántos cm sube el río por cada 1.000 m³/s más, a esta altura."""
        q = self.caudal(h)
        return (self.altura(q + 500) - self.altura(q - 500)) * 100

    def en_rango(self, h):
        return self.h[0] <= h <= self.h[-1]


# ---------------------------------------------------------------- balances
def balance_embalse(q_in=None, q_turb=None, q_spill=None, q_out=None):
    """Q_out = Q_turb + Q_spill   y   dV/dt = Q_in - Q_out  (todo en m³/s).

    dV/dt va del lado de la ENTRADA: lo que entra y no sale queda en el lago.
    """
    if q_out is None and q_turb is not None and q_spill is not None:
        q_out = q_turb + q_spill
    if q_turb is None and q_out is not None and q_spill is not None:
        q_turb = q_out - q_spill
    dv = None if q_in is None or q_out is None else q_in - q_out
    return {"q_in": q_in, "q_turb": q_turb, "q_spill": q_spill, "q_out": q_out, "dv_dt": dv}


def residuo(serie_salida, entradas, banda, tol_h=12):
    """R = Q_salida(t) - suma de Q_entrada_i(t - lag_i).

    entradas: [(nombre, serie, lag_horas)]. banda: desvío histórico del residuo (m³/s).
    Si falta una entrada no se inventa: se informa cuál y no hay residuo.
    """
    u = ultimo(serie_salida)
    usados, faltan, suma = [], [], 0.0
    if not u:
        faltan.append("caudal de salida")
    else:
        for nombre, serie, lag in entradas:
            v = valor_en(serie, u[0] - timedelta(hours=lag), tol_h)
            if v is None:
                faltan.append(nombre)
            else:
                suma += v
                usados.append({"name": nombre, "value_m3s": round(v), "lag_h": lag})
    ok = u is not None and not faltan
    return {
        "out_m3s": round(u[1]) if u else None,
        "residual_m3s": round(u[1] - suma) if ok else None,
        "uncertainty_m3s": round(banda) if ok else None,
        "inputs_used": usados,
        "missing_sensors": faltan,
    }


# ---------------------------------------------------------------- lluvia -> impacto
def indice_antecedente(lluvia_diaria, k=0.9):
    """API: cuánta agua 'recuerda' el suelo. Lista de mm por día, del más viejo al más nuevo."""
    api = 0.0
    for p in lluvia_diaria:
        api = k * api + (p or 0)
    return api


def impacto_lluvia(p5_mm, api_mm, region, curva: CurvaHQ, nivel):
    """Lluvia -> caudal -> cm en Corrientes, SOLO con la curva H-Q de Corrientes."""
    cmin, cmax = region["runoff"]
    c = cmin + (cmax - cmin) * min(1.0, api_mm / region["api_sat_mm"])
    lo, hi = max(cmin, c * 0.6), min(cmax, c * 1.4)
    vol = p5_mm * region["area_km2"] * 1000  # mm * km² = 1.000 m³
    dq = [vol * x / (region["base_days"] * 86400) for x in (lo, hi)]
    q0 = curva.caudal(nivel)
    dh = [(curva.altura(q0 + x) - nivel) * 100 for x in dq]
    return {"runoff": [round(lo, 2), round(hi, 2)], "dq_m3s": [round(x) for x in dq],
            "dh_cm": [int(5 * round(x / 5)) for x in dh]}


# ---------------------------------------------------------------- estimación a 7 días
def _diario(serie, dia: datetime, atras_max=2):
    """Valor del día; si falta, el de hasta 2 días antes."""
    for k in range(atras_max + 1):
        v = valor_en(serie, dia - timedelta(days=k), 11)
        if v is not None:
            return v
    return None


def estimar_7_dias(series, cal, curva: CurvaHQ):
    """Regresión calibrada en 2000-2026 sobre cambios de caudal aguas arriba (docs/METODO.md)."""
    u = ultimo(series.get("h_corrientes"))
    if not u:
        return {"points": [], "missing": ["altura de Corrientes"]}
    hoy, h0 = u
    hoy = hoy.astimezone(ART).replace(hour=0, minute=0)
    falta = set()

    def g(clave, k):
        v = _diario(series.get(clave), hoy - timedelta(days=k))
        if v is None:
            falta.add(clave)
        return v or 0.0

    def qc(k):
        v = _diario(series.get("h_corrientes"), hoy - timedelta(days=k))
        if v is None:
            falta.add("h_corrientes")
        return curva.caudal(v or 0)

    y, i, a, f = "q_yacyreta_out", "q_itaipu_out", "q_andresito", "h_formosa"
    x = [qc(0) - qc(1), qc(1) - qc(3),
         g(y, 0) - g(y, 1), g(y, 1) - g(y, 2), g(y, 2) - g(y, 4), g(y, 4) - g(y, 7),
         g(i, 0) - g(i, 2), g(i, 2) - g(i, 5), g(a, 0) - g(a, 2), g(a, 2) - g(a, 5),
         1000 * (g(f, 0) - g(f, 3))]
    if falta:
        return {"points": [], "missing": sorted(falta)}
    q0, pts = curva.caudal(h0), []
    for k in range(1, 8):
        m = cal["forecast"]["horizons"][str(k)]
        h = curva.altura(q0 + sum(c * v for c, v in zip(m["coef"], x)))
        b = m["band_cm"] / 100
        pts.append({"date": (hoy + timedelta(days=k)).date().isoformat(), "level_m": round(h, 2),
                    "low_m": round(h - b, 2), "high_m": round(h + b, 2)})
    return {"points": fases(h0, pts), "missing": []}


def estimar_alturas(series, modelo):
    """Formosa y Clorinda: usa CAMBIOS de altura de cada escala por separado, nunca alturas mezcladas."""
    u = ultimo(series.get(modelo["own"]))
    if not u:
        return {"points": [], "missing": [modelo["own"]]}
    hoy, h0 = u[0].astimezone(ART).replace(hour=0, minute=0), u[1]
    falta = set()

    def cambio(clave, a, b):
        v = [_diario(series.get(clave), hoy - timedelta(days=k)) for k in (a, b)]
        if None in v:
            falta.add(clave)
            return 0.0
        return v[0] - v[1]

    o, z = modelo["own"], modelo["other"]
    x = [cambio(o, 0, 1), cambio(o, 1, 3), cambio(o, 3, 7), cambio(z, 0, 1), cambio(z, 1, 3), cambio("h_corrientes", 0, 3)]
    if falta:
        return {"points": [], "missing": sorted(falta)}
    pts = []
    for k in range(1, 8):
        m = modelo["horizons"][str(k)]
        h, b = h0 + sum(c * v for c, v in zip(m["coef"], x)), m["band_cm"] / 100
        pts.append({"date": (hoy + timedelta(days=k)).date().isoformat(), "level_m": round(h, 2),
                    "low_m": round(h - b, 2), "high_m": round(h + b, 2)})
    return {"points": fases(h0, pts), "missing": []}


def fases(h0, pts, umbral_cm=3):
    """Marca cada día como subida, meseta o bajada según el cambio contra el día anterior."""
    prev = h0
    for p in pts:
        d = (p["level_m"] - prev) * 100
        p["phase"] = "subida" if d > umbral_cm else "bajada" if d < -umbral_cm else "meseta"
        prev = p["level_m"]
    return pts


# ---------------------------------------------------------------- alertas
def estado_cauce(nivel, alerta, evacuacion):
    """Estado del RÍO, solo contra los umbrales de su propio puerto."""
    if nivel is None:
        return "sin_dato"
    if alerta is None or evacuacion is None:
        return "sin_umbral"
    return "evacuacion" if nivel >= evacuacion else "alerta" if nivel >= alerta else "normal"


def estado_desagues(nivel, cota_reflujo, lluvia_hoy_prob=None, margen=0.30):
    """Estado del DRENAJE URBANO: es otro problema que el desborde del río."""
    if nivel is None or cota_reflujo is None:
        return "sin_dato"
    if nivel >= cota_reflujo:
        return "reflujo_con_lluvia" if (lluvia_hoy_prob or 0) >= 60 else "reflujo"
    return "atencion" if nivel >= cota_reflujo - margen else "normal"


def percentil(valor, cuantiles):
    """% de los días históricos que estuvieron por debajo. cuantiles: [[pct, valor], ...]"""
    if valor is None or not cuantiles:
        return None
    if valor >= cuantiles[-1][1]:
        return cuantiles[-1][0]
    if valor <= cuantiles[0][1]:
        return cuantiles[0][0]
    return round(CurvaHQ._interp(valor, [c[1] for c in cuantiles], [c[0] for c in cuantiles]), 1)


def vencido(t: datetime, ahora: datetime, ttl_h: float) -> bool:
    return (ahora - t).total_seconds() > ttl_h * 3600
