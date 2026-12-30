#!/usr/bin/env python3
"""Anota correcciones del pasado en data/correcciones_datos.json. Una corrección ya anotada NO se vuelve a calcular ni se pisa: solo se agregan las que faltan.

  python scripts/corregir_pasado.py [carpeta]     carpeta: dónde guardar lo bajado del INA
  python scripts/corregir_pasado.py --control     no escribe: dice si algún original cambió y ya no coincide con lo anotado

Para agregar una: sumarla a A_MANO, con su prueba, y correr esto. Usa numpy y pandas; leerlas (pasado.py) no.
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import fuentes as fu  # noqa: E402
import pasado  # noqa: E402
from medir_calidad import DIA, INA, diaria, serie_ina  # noqa: E402

HOY = "2026-12-30"  # cuándo se comprobó lo de A_MANO
VECINOS = "comparación con los puertos vecinos (scripts/medir_calidad.py)"
# (id, serie, desde, hasta, tipo, valores nuevos o None = no hay lectura que sirva, estado, motivo, fuente)
A_MANO = [
    ("rosario-1990", "h_rosario", "1990-05-09", "1995-12-31", "escala", None, "aprobada", "Marca un metro menos que lo que dicen los vecinos. El 1/1/1996 salta 1,01 m en un día, con Concepción y Asunción quietas. El comienzo es aproximado.", VECINOS),
    ("rosario-2000", "h_rosario", "2000-12-18", "2002-12-19", "escala", None, "aprobada", "Marca cerca de un metro de más. Entre el 19 y el 22/12/2002 baja 1,51 m, con los vecinos quietos. El comienzo es aproximado.", VECINOS),
    ("rosario-2011", "h_rosario", "2011-02-19", "2011-08-31", "lectura", None, "aprobada", "Marca unos dos metros menos que lo que dicen los vecinos. Del 25/8 al 1/9 sube 30 cm exactos por día, con Concepción quieta: parecen números puestos, no leídos.", VECINOS),
    ("rosario-2012a", "h_rosario", "2011-12-06", "2012-04-06", "lectura", None, "aprobada", "No acompaña a los vecinos: un metro de más, sin salto claro.", VECINOS),
    ("rosario-2012b", "h_rosario", "2012-11-26", "2013-04-04", "lectura", None, "aprobada", "No acompaña a los vecinos: un metro de más; sube 30 cm por día tres días seguidos.", VECINOS),
    ("itaibate-1995", "h_itaibate", "1995-09-01", "1995-12-30", "lectura", None, "aprobada", "Casi quieta en 0,6 a 0,8 m, y un metro por debajo de lo que dicen Paso de la Patria y Corrientes. Itatí sí coincide con ellos. El 1/1/1996 salta a 1,5 m.", VECINOS),
    ("clorinda-2026", "h_clorinda", "2026-01-30", "2026-04-15", "copia", None, "aprobada", "Es la altura de Asunción más un número fijo (1,12 m y después 1,22 m), con el río moviéndose: copiada, no leída. Lo normal son unos 0,6 m. El 16/4 baja 47 cm mientras Asunción sube 24 y Formosa 27.", "Asunción (DMH) y Formosa (Prefectura), los mismos días"),
    ("clorinda-2026-enero", "h_clorinda", "2026-01-07", "2026-01-29", "lectura", None, "dudosa", "Entre 0,9 y 1,2 m más que Asunción, cuando lo normal son 0,6. No es una copia exacta: no se sabe desde qué día está mal.", "Asunción (DMH), los mismos días"),
    ("clorinda-2015", "h_clorinda", "2015-11-05", "2015-12-03", "copia", None, "dudosa", "Asunción más 0,50 m exactos durante 29 días en que el río se movió 2 metros. Parece copiada, pero la diferencia es la normal: el valor puede estar bien.", "Asunción (DMH), los mismos días"),
    ("rosario-1985", "h_rosario", "1985-10-30", "1985-11-30", "copia", None, "dudosa", "Asunción menos 0,05 m exactos durante 32 días. Parece copiada de Asunción, o al revés.", "Asunción (DMH), los mismos días"),
    ("iguazu-2014", "h_iguazu", "2014-06-10", "2014-06-10", "restaurada", [38.6], "aprobada", "Se había borrado porque subió 10,1 m en un día y el límite es 10. Pero fue la crecida del Iguazú: el 9/6 marcó 28,5, el 11/6 marcó 36,1 y Salto Caxias soltó 21.304 m³/s el 8/6.", "INA, serie 26251, y ONS de Brasil"),
]


def historia():
    a = pasado.alturas(False)
    ix = pd.date_range(a["from"], periods=len(a["levels"]["corrientes"]))
    return pd.DataFrame({"h_" + k: v for k, v in a["levels"].items()} | {"q_yacyreta_out": a["yacyreta_m3s"]}, index=ix, dtype=float)


def lista(s):
    return [None if np.isnan(z) else round(float(z), 2) for z in s]


def fechas(H, carpeta):
    """Los días guardados un día antes de lo que corresponde: el INA fecha a las 0 h de acá, y en los horarios de verano eso caía en el día anterior."""
    crudas = {"h_" + p: diaria(serie_ina(carpeta, s, lo=-3, hi=50)) for p, s in INA.items()} | {"q_yacyreta_out": diaria(serie_ina(carpeta, 26685, lo=0))}
    ver = pd.Series([(d + DIA / 2).tz_localize(fu.ARGENTINA).utcoffset() == timedelta(hours=-2) for d in H.index], H.index)
    for _, x in ver[ver].groupby((ver != ver.shift()).cumsum()[ver]):
        ix = pd.date_range(x.index[0] - DIA, x.index[-1] + DIA)
        for p, r in crudas.items():
            v = r.reindex(ix)
            v = v.where(v.notna(), H[p].reindex(ix).where(ix.isin([ix[0], ix[-1]])))  # los bordes que el INA no trae quedan como estaban
            if v.notna().any() and ((v - H[p].reindex(ix)).abs() > .005).any():
                yield (f"fecha-{p}-{ix[0].year}", p, str(ix[0].date()), str(ix[-1].date()), "fecha", lista(v), "aprobada", "Cada lectura estaba guardada un día antes: con el horario de verano de esa época, las 0 h caían en el día anterior.", f"INA, serie {INA.get(p[2:], 26685)}, con la hora que regía entonces")


def main():
    H = historia()
    p = pasado.D / pasado.ARCHIVO
    d = json.loads(p.read_text("utf-8"))
    if "--control" in sys.argv:
        for c in d["corrections"]:
            raros = pasado.aplicar(lista(H[c["series"]]), str(H.index[0].date()), c["series"], [c])[1]
            print(c["id"], c["status"], "bien" if not raros else f"{len(raros)} días ya no coinciden: {raros[:3]}")
        return
    ya, n = {c["id"] for c in d.setdefault("corrections", [])}, 0
    for i, s, a, b, tipo, nuevo, estado, motivo, fuente in [*fechas(H, next(iter(sys.argv[1:]), "/tmp")), *A_MANO]:
        if i in ya:
            continue
        viejo = lista(H[s][a:b])
        d["corrections"].append({"id": i, "series": s, "from": a, "to": b, "kind": tipo, "status": estado, "reason": motivo, "source": fuente, "checked_by": "analista de datos (Claude)", "checked_at": HOY if tipo != "fecha" else str(date.today()),
                                 "before": viejo, "after": nuevo or [None] * len(viejo)})
        n += 1
    d["note"] = "Correcciones del pasado, guardadas una sola vez. Las lee scripts/pasado.py: «aprobada» se aplica, «dudosa» solo se anota. Los archivos originales no se tocan. Se agregan con scripts/corregir_pasado.py. Ver REGLAS.md, «El pasado se corrige una sola vez»."
    p.write_text("{" + f'"note":{json.dumps(d["note"], ensure_ascii=False)},"corrections":[\n' + ",\n".join(json.dumps(c, ensure_ascii=False, separators=(",", ":")) for c in d["corrections"]) + "\n]}\n", "utf-8")
    print("agregadas", n, "de", len(d["corrections"]))


if __name__ == "__main__":
    main()
