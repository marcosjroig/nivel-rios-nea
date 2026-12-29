#!/usr/bin/env python3
"""Cuando la cuenta de la altura y el agua que viene en camino dicen las dos que el río baja, ¿bajó? Necesita numpy y pandas. Menos de un minuto.
Escribe data/acuerdo.json. La cuenta se rehace sin mirar esa temporada ni las vecinas; los caudales, con el día de atraso con que se publican."""
import json

import numpy as np

import calibrar_lluvia as C
import lluvia as W
import medir_certeza as M
from acuerdo import ARCHIVO, SERIES
from contraprueba import ARCHIVO as VIAJE
from reglas import REGLAS

R = REGLAS["acuerdo"]


def main():
    k, viaje = R["dias"], json.loads(VIAJE.read_text("utf-8"))["travel"]
    q = C._q.interpolate(limit=3, limit_area="inside").reindex(C.H.index).shift(1)
    dq = sum(p * (q[n].shift(max(0, int(d) - 1 - k)) - q[n].shift(int(d) - 1)) for n in SERIES for d, p in viaje[n]["high"].items())
    out = {}
    for c in ("corrientes", "paso_patria", "itati"):
        m, y = C.MODELO[c], C.H[c]
        desde = m["evac_m"] - 1
        cols = W.opciones(m)[0][1]
        dias = np.array(y >= desde) & C.matriz([x for x in cols if x[0] != "f" and not C.usa_caudal(x)]).notna().all(axis=1).values & dq.notna().values
        t, h = C.ANIO[dias], y.values[dias]
        r, p = M.realidad(y, dias)[:, k - 1], M.caminos(m, cols, dias)[:, k - 1]
        baja, agua, ok = p <= h - R["baja_cm"] / 100, dq.values[dias] < 0, np.isfinite(r)

        def medir(z):
            v = (r < h)[z].astype(float)
            return {"days": int(z.sum()), "seasons": len(np.unique(t[z])), "pct": int(100 * v.mean()) if z.any() else None, "pct_seasons": int(100 * M.por_temporada(v, t[z]).mean()) if z.any() else None}
        otros = ok & (t < M.ESTA)
        out[c] = {"from_m": desde, "both": medir(otros & baja & agua), "only_level": medir(otros & baja & ~agua), "any": medir(otros), "this_flood": medir(ok & (t >= M.ESTA) & baja & agua), "high": medir(otros & baja & agua & (h >= m["evac_m"]))}
        print(c, out[c])
    ARCHIVO.write_text(json.dumps({"note": f"Generado por scripts/medir_acuerdo.py. pct: de cada 100 días, en cuántos el río estaba más bajo {k} días después. pct_seasons: lo mismo, con cada temporada pesando igual. this_flood: esta crecida, no entra en los demás", "days_ahead": k, "rivers": out}, ensure_ascii=False, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    main()
