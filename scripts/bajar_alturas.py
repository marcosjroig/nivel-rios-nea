#!/usr/bin/env python3
"""Altura diaria de cada puerto desde 1981 (INA / Prefectura) y caudal de Yacyretá desde 1994. Escribe data/alturas_historicas.json.

Son las mismas escalas que la página lee todos los días. Dos pedidos por puerto, con pausa.
Los puertos de Paraguay (DMH) vienen de a 15 días por página: se conserva lo ya bajado y se piden solo los días nuevos. Desde cero tarda media hora por puerto.
"""
import json
import time
from datetime import date, timedelta
from pathlib import Path

import fuentes as fu
from reglas import REGLAS

D = Path(__file__).resolve().parent.parent / "data"
# puerto: (media diaria, lecturas sueltas). La segunda completa los días que le faltan a la primera
SERIES = {"corrientes": (26261, 19), "clorinda": (26297, 55), "formosa": (26299, 57), "itati": (26259, 17), "paso_patria": (26260, 18), "itaibate": (26258, 16),
          "iguazu": (26251, 9), "posadas": (26256, 14)}
YACYRETA = 26685
PAGINAS = 1200  # 15 días por página: lo que hace falta para volver a 1981
SALTO = REGLAS["salto_imposible_m"]  # m contra el valor del medio de esa semana. Más que eso es un error de carga, como un 0,32 entre dos 3,40


def sin_errores(v, salto):
    """Borra los valores sueltos imposibles. No los corrige: quedan como día sin dato."""
    def raro(i):
        cerca = sorted(x for x in v[max(0, i - 3):i + 4] if x is not None)
        return abs(v[i] - cerca[len(cerca) // 2]) > salto
    return [None if x is None or raro(i) else x for i, x in enumerate(v)]


def historia(series, lo, hi, dias, ini):
    v = {}
    for s in series:
        js = json.loads(fu.bajar(f"{fu.A5}/obs/puntual/observaciones?series_id={s}&timestart={ini}&timeend={dias[-1]}", timeout=180))
        for t, x in fu.parse_observaciones(js, lo, hi):
            v.setdefault(t[:10], x)
        time.sleep(1)
    return [v.get(d) for d in dias]


def paraguay(puerto, dias, vieja):
    """vieja: {día: altura} ya guardada. Se piden páginas hasta llegar a una fecha que ya estaba."""
    codigo, nombre, lo, hi = fu.DMH_PUERTOS[puerto]
    v, hasta = dict(vieja), max(vieja, default=dias[0])
    for n in range(1, PAGINAS + 1):
        pts = fu.parse_dmh(fu.bajar(f"{fu.DMH}{codigo}&page={n}").decode("utf-8", "replace"), nombre, lo, hi)
        v.update(pts)
        if min(pts) <= hasta:
            break
        time.sleep(.4)
    return [v.get(d) for d in dias]


def main():
    ini, fin = date(1981, 1, 1), date.today() - timedelta(days=1)
    dias = [(ini + timedelta(days=i)).isoformat() for i in range((fin - ini).days + 1)]
    al = json.loads((D / "alturas_historicas.json").read_text("utf-8"))
    guardada = lambda p: {(ini + timedelta(days=i)).isoformat(): x for i, x in enumerate(al["levels"].get(p, [])) if x is not None}  # noqa: E731
    sal = {"nota": "Generado por scripts/bajar_alturas.py. Altura diaria (m) en la escala de cada puerto. INA / Prefectura Naval y DMH Paraguay.", "from": ini.isoformat(),
           "levels": {k: sin_errores(historia(s, -3, 50, dias, ini), SALTO.get(k, SALTO["otros"])) for k, s in SERIES.items()}
           | {k: sin_errores(paraguay(k, dias, guardada(k)), SALTO["otros"]) for k in fu.DMH_PUERTOS}, "yacyreta_m3s": historia([YACYRETA], 0, 90000, dias, ini)}
    (D / "alturas_historicas.json").write_text(json.dumps(sal, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(fin, {k: sum(x is not None for x in v) for k, v in sal["levels"].items()})


if __name__ == "__main__":
    main()
