#!/usr/bin/env python3
"""Mide las reglas para sumar cada día los datos de ayer al pasado (REGLAS.md, "El pasado se completa solo"). No escribe ningún dato: solo muestra.

  python scripts/medir_pasado_diario.py CARPETA            falsas alarmas y errores puestos a propósito, con la historia guardada
  python scripts/medir_pasado_diario.py CARPETA --bajar    además baja del INA a CARPETA cuándo se cargó cada lectura y repite la incorporación día por día

Cada control mira solo lo que se sabía ese día: lo de hoy y lo de antes. El control de vecinos aprende con 2010-2021 y se mide de 2022 en adelante.
"""
import json
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

import bajar_alturas as ba
import fuentes as fu
import pasado
from reglas import REGLAS

INI, APRENDE, MIDE = date(1981, 1, 1), (date(2010, 1, 1), date(2022, 1, 1)), date(2022, 1, 1)
VECINOS = {"corrientes": ["paso_patria", "itati"], "paso_patria": ["corrientes", "itati"], "itati": ["paso_patria", "itaibate"], "itaibate": ["itati", "paso_patria"],
           "clorinda": ["asuncion", "formosa"], "formosa": ["clorinda", "asuncion"], "asuncion": ["clorinda", "rosario"], "concepcion": ["rosario"], "rosario": ["concepcion", "asuncion"]}
SALTO = {"corrientes": .6, "clorinda": .5, "formosa": .7, "itati": 1.1, "paso_patria": .7, "itaibate": 1.2, "iguazu": 7, "posadas": .7, "asuncion": .45, "concepcion": .6, "rosario": .55}
FACTOR = {"itaipu": 1.3, "itaipu_in": 1.35, "porto_primavera": 1.55, "yacyreta": 1.45, "paranaiba": 2.35, "paranapanema": 2.8, "iguazu": 4.6, "tiete": 4.1, "ivai": 3.3, "piquiri": 4.5,
          "amambai": 2.3, "iguatemi": 1.85, "ivinhema": 1.5}  # el Grande se controla solo por rango: pasa de 1172 a 5 m3/s por maniobras de la represa
QUIETO, MOVIDO = 4, .15  # días iguales y cuánto se movió el vecino (m)
COPIA, COPIA_MOVIDO = 6, .3  # días con la misma diferencia y cuánto se movió el río (m). Con 0,15 daba 7 falsas alarmas por año; con 0,3, menos de una


def n(d):
    return (d - INI).days


def salto(v, i, lim):
    """Contra la última lectura buena de los 3 días de antes."""
    a = [v[j] for j in range(i - 1, i - 4, -1) if v[j] == v[j]]
    return bool(a) and abs(v[i] - a[0]) > lim


def quieto(v, vec, i):
    """El mismo número QUIETO días seguidos mientras un vecino se movió."""
    t = v[i - QUIETO + 1:i + 1]
    return bool(np.all(t == t[0])) and any(np.nanmax(x) - np.nanmin(x) >= MOVIDO for u in vec if np.isfinite(x := u[i - QUIETO + 1:i + 1]).sum() >= 2)


def copia(v, vec, i):
    """La diferencia con un vecino es siempre la misma (1 cm), con el río en movimiento: no es una lectura, es una copia."""
    a = v[i - COPIA + 1:i + 1]
    return bool(np.isfinite(a).all()) and np.ptp(a) >= COPIA_MOVIDO and any(np.isfinite(b := u[i - COPIA + 1:i + 1]).all() and np.ptp(a - b) <= .0101 for u in vec)


class Vecinos:
    """Cambio de un día deducido de los vecinos. Se alarma arriba de 'lim' m."""

    def __init__(self, H, p):
        self.v, self.u, a, b = H[p], [H[q] for q in VECINOS[p]], n(APRENDE[0]), n(APRENDE[1])
        X, y = self.matriz(range(a, b)), np.array([self.v[i] - self.v[i - 1] for i in range(a, b)])
        ok = np.isfinite(X).all(1) & np.isfinite(y)
        self.c = np.linalg.lstsq(X[ok], y[ok], rcond=None)[0]
        self.lim = round(max(.15, float(np.quantile(np.abs(y[ok] - X[ok] @ self.c), .998))), 2)

    def matriz(self, dias):
        return np.array([[1.0, self.v[i - 1] - self.v[i - 2], *(z for u in self.u for z in (u[i] - u[i - 1], u[i - 1] - u[i - 2]))] for i in dias])

    def __call__(self, v, i):
        guard, self.v = self.v, v
        x = self.matriz([i])[0]
        self.v = guard
        e = v[i] - v[i - 1] - x @ self.c
        return bool(np.isfinite(e)) and abs(e) > self.lim


def alarmas(p, v, H, vec, i):
    if v[i] != v[i]:
        return set()
    u = [H[q] for q in VECINOS.get(p, [])]
    r = {"salto": salto(v, i, SALTO[p]), "quieto": quieto(v, u, i), "copia": copia(v, u, i), "vecinos": p in vec and vec[p](v, i)}
    return {k for k, x in r.items() if x}


def alturas():
    H = {k: np.array([np.nan if x is None else x for x in v], float) for k, v in pasado.alturas()["levels"].items()}
    vec, rng = {p: Vecinos(H, p) for p in VECINOS}, np.random.default_rng(7)
    print("ALTURAS, de 2022 en adelante. Falsas alarmas por año y, de 200 errores puestos a propósito, cuántos se ven")
    for p, v in H.items():
        dias = [i for i in range(n(MIDE), len(v)) if np.isfinite(v[i])]
        al, anios = {i: alarmas(p, v, H, vec, i) for i in dias}, len(dias) / 365.25
        por = {k: round(sum(k in a for a in al.values()) / anios, 1) for k in ("salto", "quieto", "copia", "vecinos")}
        alto = [i for i in dias if i >= n(date(2026, 11, 1))]
        visto = {}
        for nombre, cambia in (("+1 m", lambda i: v[i] + 1), ("+30 cm", lambda i: v[i] + .3), ("día corrido", lambda i: v[i - 1])):
            k = 0
            for i in rng.choice(dias[10:], 200):
                w = v.copy()
                w[i] = cambia(i)
                k += bool(alarmas(p, w, H, vec, i))
            visto[nombre] = k
        print(f"  {p:12} límite de vecinos {vec[p].lim if p in vec else '—':>4} | total {sum(bool(a) for a in al.values()) / anios:4.1f}/año {por} | nov-dic 2026: {sum(bool(al[i]) for i in alto)} de {len(alto)} | errores vistos {visto}")
    crudo = np.array([np.nan if x is None else x for x in pasado.alturas(False)["levels"]["clorinda"]], float)
    t = [i for i in range(n(date(2026, 1, 30)), n(date(2026, 4, 16)))]
    c = [i for i in t if alarmas("clorinda", crudo, {**H, "clorinda": crudo}, vec, i)]
    print(f"  Clorinda copiada de Asunción (30/1 al 15/4/2026): {len(c)} de {len(t)} días marcados, el primero {INI + timedelta(days=c[0]) if c else 'ninguno'}")
    return H, vec


def caudales():
    q, a = pasado.caudales(), pasado.alturas()
    F = {**{k: (v, date.fromisoformat(q["from"])) for k, v in q["flow"].items()}, "yacyreta": (a["yacyreta_m3s"], INI)}
    print("CAUDALES, de 2015 en adelante. Días marcados por cambio de un día para otro")
    for k, f in FACTOR.items():
        v, d0 = F[k]
        m = [(d0 + timedelta(days=i)).isoformat() for i in range((date(2015, 1, 1) - d0).days, len(v)) if v[i] and v[i - 1] and max(v[i] / v[i - 1], v[i - 1] / v[i]) > f]
        print(f"  {k:16} por {f} o más: {len(m) / 12:.1f} por año; en nov-dic 2026: {sum(x >= '2026-11' for x in m)}")


def simular(carpeta, desde=date(2026, 6, 1), hora=17):
    """Cada tarde se piden los últimos días al INA y se agrega lo que ya estaba cargado a esa hora. Al final se compara con lo guardado."""
    f = Path(carpeta) / "ina_carga.json"
    if "--bajar" in sys.argv or not f.exists():
        ini, fin = desde - timedelta(days=60), date.today() + timedelta(days=1)
        f.write_text(json.dumps({s: [[fu._iso(o["timestart"]), o["valor"], o["timeupdate"]] for o in json.loads(fu.bajar(
            f"{fu.A5}/obs/puntual/observaciones?series_id={s}&timestart={ini}&timeend={fin}", timeout=180))] for ss in ba.SERIES.values() for s in ss}))
    T, G = json.loads(f.read_text()), pasado.alturas(False)["levels"]
    print(f"INCORPORACIÓN día por día desde el {desde}, a las {hora} h. OJO: el INA guarda solo la última vez que tocó cada lectura; el atraso medido es un techo")
    for p, (media, suelta) in ba.SERIES.items():
        fin = min(date.today() - timedelta(days=2), INI + timedelta(days=len(G[p]) - 1))
        dias = [desde + timedelta(days=i) for i in range((fin - desde).days + 1)]
        S = {}
        for s in (media, suelta):
            for t, x, u in (o for o in T[str(s)] if o[1] is not None and o[2]):
                S.setdefault(t[:10], []).append((datetime.fromisoformat(u.replace("Z", "+00:00")), round(float(x), 2), s))
        def sabido(d, corrida):  # noqa: E306
            ya = [z for z in S.get(d.isoformat(), []) if z[0] <= corrida]
            return next((z[1] for z in ya if z[2] == media), ya[0][1] if ya else None)
        atraso, final, cambia = {}, {}, 0
        for d in dias:
            for k in range(1, 31):
                x = sabido(d, datetime(d.year, d.month, d.day, hora, tzinfo=timezone(timedelta(hours=-3))) + timedelta(days=k))
                if x is not None:
                    if d not in atraso:
                        atraso[d] = k
                    elif final[d] != x:
                        cambia += 1
                    final[d] = x
        c = [atraso.get(d) for d in dias]
        mal = [(str(d), final.get(d), G[p][n(d)]) for d in dias if (final.get(d) is None) != (G[p][n(d)] is None) or final.get(d) is not None and abs(final[d] - G[p][n(d)]) > .006]
        print(f"  {p:12} {len(dias)} días: al día siguiente {c.count(1)}, 2 días {c.count(2)}, 3 a 5 {sum(3 <= (x or 0) <= 5 for x in c)}, 6 a 10 {sum(6 <= (x or 0) <= 10 for x in c)}, más {sum((x or 0) > 10 for x in c)}, nunca {c.count(None)} | cambió después {cambia} | distinto de lo guardado {len(mal)} {mal[:3]}")


if __name__ == "__main__":
    assert REGLAS["salto_imposible_m"]["otros"] == 1.5
    alturas()
    caudales()
    if len(sys.argv) > 1:
        simular(sys.argv[1])
