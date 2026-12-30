#!/usr/bin/env python3
"""¿Cuánto pesan el Bermejo y el Pilcomayo? Escribe data/bermejo_pilcomayo.json. Necesita pandas.

  python scripts/medir_bermejo.py [carpeta]     carpeta: dónde guardar lo bajado del INA, para no pedirlo otra vez

Los puestos dan la ALTURA al día (estación automática). El caudal se publica con meses de atraso: el de hoy se deduce con los días de los últimos años que tuvieron la misma altura. Deducido, no medido.
OJO con los nombres del INA: la serie 35887 ("Puerto Bermejo") y la 35888 ("Puerto Pilcomayo") son caudales del río PARAGUAY, no de estos ríos."""
import json
import sys
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

import fuentes as fu

D = Path(__file__).resolve().parent.parent / "data"
RIOS = {"bermejo": {"name": "Bermejo", "place": "El Colorado", "flow": 35886, "level": 29684, "daily_level": 26506}, "pilcomayo": {"name": "Pilcomayo", "place": "Misión La Paz", "flow": 6363, "level": 29998, "daily_level": 37849}}
CORRIENTES, DESDE_ANIOS, CERCA_M = 26616, 5, .1  # el cauce se mueve: solo los últimos años con dato


def serie(sid, carpeta):
    p = Path(carpeta) / f"{sid}.json"
    if not p.exists():
        p.write_bytes(fu.bajar(f"{fu.A5}/obs/puntual/observaciones?series_id={sid}&timestart=2000-01-01&timeend={date.today()}", timeout=180))
        time.sleep(2)
    v = {pd.Timestamp(t[:10]): x for t, x in fu.parse_observaciones(json.loads(p.read_text("utf-8")), 0.02, 90000)}
    return pd.Series(v, dtype=float).sort_index()


def curva(j):
    """[altura, caudal de 1 de cada 10, del medio, de 9 de cada 10], cada 20 cm."""
    out = []
    for x in np.arange(np.floor(j.h.min() * 5) / 5, j.h.max(), .2):
        z = j.q[abs(j.h - x) <= CERCA_M]
        if len(z) >= 10:
            out.append([round(float(x), 1), *(round(float(v)) for v in z.quantile([.1, .5, .9]))])
    return out


def main():
    carpeta, out = sys.argv[1] if len(sys.argv) > 1 else "/tmp", {}
    c = serie(CORRIENTES, carpeta)
    for k, r in RIOS.items():
        q, h, a = (serie(r[x], carpeta) for x in ("flow", "level", "daily_level"))
        j = pd.concat({"q": q, "h": h}, axis=1, sort=True).dropna()
        ult = j[j.index >= j.index[-1] - pd.Timedelta(days=365 * DESDE_ANIOS)]
        dif = (h - a).dropna()
        tabla, e = curva(ult), []
        for y in sorted(set(ult.index.year)):  # cada año, con la curva de los otros
            t, x = curva(ult[ult.index.year != y]), ult[ult.index.year == y]
            e += list(abs(np.interp(x.h, [v[0] for v in t], [v[2] for v in t]) - x.q)) if len(t) > 5 else []
        pct = (100 * q / c).dropna()
        ver = pct[pct.index.month.isin((12, 1))]
        out[k] = {**r, "flow_until": str(q.index[-1].date()), "level_m_to_m3s": tabla, "error_m3s": round(float(np.mean(e))) if e else None, "level_gap_cm": round(100 * float(dif[abs(dif) < 3].abs().median())),
                  "typical_m3s": round(float(q.median())), "dec_jan_m3s": [round(float(v)) for v in q[q.index.month.isin((12, 1))].quantile([.5, .9])], "highest_m3s": round(float(q.max())),
                  "pct_of_corrientes": {"days": len(pct), "seasons": len(set(pct.index.year + (pct.index.month >= 7))), "median": round(float(pct.median()), 1), "dec_jan_median": round(float(ver.median()), 1), "dec_jan_p90": round(float(ver.quantile(.9)), 1), "highest": round(float(pct.max()), 1)}}
        x = float(a.iloc[-1])
        print(k, a.index[-1].date(), x, "m; hace 7 días", a.get(a.index[-1] - pd.Timedelta(days=7)), "; deducido", [round(float(np.interp(x, [t[0] for t in tabla], [t[i] for t in tabla]))) for i in (1, 2, 3)], out[k])
    (D / "bermejo_pilcomayo.json").write_text(json.dumps({"note": "Generado por scripts/medir_bermejo.py. daily_level: serie del INA con la altura al día. level_m_to_m3s: altura y caudal (1 de cada 10, el del medio, 9 de cada 10) en los últimos años con dato. El caudal de hoy sale de ahí: deducido, no medido. "
                                                               "El Pilcomayo se mide 600 km antes de su final y se desparrama en bañados: su % es lo que pasa por ese puesto, no lo que llega al Paraguay", **out}, ensure_ascii=False, indent=1) + "\n", "utf-8")


if __name__ == "__main__":
    main()
