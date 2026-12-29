#!/usr/bin/env python3
"""Caudal diario oficial (ONS, Brasil) desde 2000: represas del Alto Paraná y ríos medidos entre Porto Primavera e Itaipú. Escribe data/caudales_historicos.json."""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import fuentes as fu

D = Path(__file__).resolve().parent.parent / "data"
RIOS = {"itaipu": "ITAIPU", **fu.ONS_AFLUENTES}  # lo que sale de cada represa


def anio(y):
    txt = fu.bajar(fu.ONS.format(y=y), timeout=180).decode("utf-8", "replace")
    r = {k: fu.parse_ons(txt, e, 400)["q_itaipu_out"] for k, e in RIOS.items()}
    r["itaipu_in"] = fu.parse_ons(txt, "ITAIPU", 400)["q_itaipu_in"]
    postos = fu.parse_postos(fu.bajar(fu.POSTOS.format(y=y), timeout=180).decode("utf-8", "replace"), 400)
    return r | {k[2:]: v for k, v in postos.items() if not k.startswith("q_af_")}


def main():
    todo = {}
    with ThreadPoolExecutor(4) as ex:
        for r in ex.map(anio, range(2000, date.today().year + 1)):  # si falta un año, se corta: no se guarda a medias
            for k, v in r.items():
                todo.setdefault(k, {}).update({a[:10]: b for a, b in v})
    ini, fin = date(2000, 1, 1), date.fromisoformat(max(max(v) for v in todo.values()))
    dias = [(ini + timedelta(days=i)).isoformat() for i in range((fin - ini).days + 1)]
    sal = {"nota": "Generado por scripts/bajar_caudales.py. m3/s, un valor por día", "source": "ONS Brasil", "from": ini.isoformat(), "flow": {k: [v.get(d) for d in dias] for k, v in todo.items()}}
    (D / "caudales_historicos.json").write_text(json.dumps(sal, ensure_ascii=False, separators=(",", ":")), "utf-8")
    print(fin, {k: sum(x is not None for x in v) for k, v in sal["flow"].items()})


if __name__ == "__main__":
    main()
