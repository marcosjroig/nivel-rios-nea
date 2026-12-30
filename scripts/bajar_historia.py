#!/usr/bin/env python3
"""Baja la historia que usa la calibración: lluvia diaria por afluente (NASA POWER, desde 1981) e índice ONI de El Niño (NOAA).

  python scripts/bajar_historia.py             todo de nuevo: reescribe la lluvia original. Solo a mano, antes de un reajuste
  python scripts/bajar_historia.py --solo-oni  solo El Niño: lo que corre solo una vez por mes
"""
import json
import sys
import time
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fuentes import bajar  # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "data"
POWER = "https://power.larc.nasa.gov/api/temporal/daily/point?parameters=PRECTOTCORR&community=AG&format=JSON"
ONI = "https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt"


def parse_oni(txt):
    """Filas 'DJF 1950 total anom' -> [[trimestre, año, anomalía]]."""
    return [[p[0], int(p[1]), float(p[3])] for p in (x.split() for x in txt.splitlines()[1:]) if len(p) == 4]


def lluvia():
    desde, hasta = date(1981, 1, 1), date.today() - timedelta(days=3)
    dias = (hasta - desde).days + 1
    out = {"nota": "mm por día, promedio de los puntos de data/subcuencas.json. null = sin dato.", "source": "NASA POWER (PRECTOTCORR)",
           "from": desde.isoformat(), "rain": {}}
    for rio, subs in json.loads((DATA / "subcuencas.json").read_text("utf-8"))["rios"].items():
        for s in subs:
            suma, n = [0.0] * dias, [0] * dias
            for lat, lon in s["points"]:
                js = json.loads(bajar(f"{POWER}&latitude={lat}&longitude={lon}&start={desde:%Y%m%d}&end={hasta:%Y%m%d}", timeout=180))
                for k, v in js["properties"]["parameter"]["PRECTOTCORR"].items():
                    i = (date(int(k[:4]), int(k[4:6]), int(k[6:])) - desde).days
                    if v >= 0 and i < dias:
                        suma[i] += v
                        n[i] += 1
                time.sleep(1)
            out["rain"][s["id"]] = [round(a / b, 1) if b else None for a, b in zip(suma, n)]
            print(s["id"], sum(1 for x in n if x), "días", flush=True)
    (DATA / "lluvia_historica.json").write_text(json.dumps(out, separators=(",", ":")), "utf-8")


def main():
    if "--solo-oni" not in sys.argv:
        lluvia()
    oni = parse_oni(bajar(ONI).decode())
    (DATA / "oni.json").write_text(json.dumps({"source": "NOAA CPC", "url": ONI, "oni": oni}, separators=(",", ":")), "utf-8")
    print("ONI hasta", oni[-1])


if __name__ == "__main__":
    main()
