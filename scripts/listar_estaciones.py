#!/usr/bin/env python3
"""Lista las escalas del INA con datos recientes en la cuenca, para saber qué se puede leer."""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fuentes import A5, bajar  # noqa: E402

out = []
for var in (2, 4, 39, 40):
    js = json.loads(bajar(f"{A5}/obs/puntual/series?format=geojson&var_id={var}", timeout=120))
    for f in js.get("features", []):
        p, g = f.get("properties", {}), (f.get("geometry") or {}).get("coordinates") or [0, 0]
        if -31 < g[1] < -14 and -66 < g[0] < -44:
            out.append({k: p.get(k) for k in ("id", "nombre", "rio", "estacion_id", "proc_id", "timeend", "public", "data_availability", "fuente")} | {"var": var, "lat": round(g[1], 2), "lon": round(g[0], 2)})
Path(__file__).resolve().parent.parent.joinpath("data/estaciones_ina.json").write_text(json.dumps(out, ensure_ascii=False, indent=0), "utf-8")
print(len(out))
