#!/usr/bin/env python3
"""Suma al pasado los días que ya terminaron: alturas, caudales y lluvia. Escribe data/pasado_diario.json.

  python scripts/sumar_dias.py

Corre después de cada actualización y no baja nada: usa lo que ella dejó en data/insumos.json, que trae los últimos 45 días. Por eso, si se
saltearon días, los completa solo. Reglas en REGLAS.md, "El pasado se completa solo".
- Los originales no se tocan. Lo nuevo va aparte y scripts/pasado.py lo une al leer.
- Un día sumado sigue a la fuente hasta que queda firme. Después no cambia. Todo cambio de la fuente se anota en "revised", se haya aplicado o no.
- Lo dudoso se anota en "doubtful" y no entra. Se vuelve a mirar en cada corrida: si los días siguientes lo confirman, entra.
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import completar  # noqa: E402
import fuentes as fu  # noqa: E402
import pasado  # noqa: E402
from motor import ART  # noqa: E402
from reglas import REGLAS  # noqa: E402

D = Path(__file__).resolve().parent.parent / "data"
C, SALTO = REGLAS["pasado_diario"], REGLAS["salto_imposible_m"]
NOTA = "Generado por scripts/sumar_dias.py. Días que se suman a la historia, sin tocar los originales. Se lee con scripts/pasado.py. m, m3/s y mm por día"


def series():
    """clave de la historia: (serie de insumos, fuente, mínimo, máximo). La misma serie y la misma fuente con que se armó cada historia: nunca una de respaldo."""
    s = {f"h_{k[2:]}": (k, "ina_a5", lo, hi) for k, (_, _, lo, hi) in fu.INA_ESTACIONES.items()} | {f"h_{k}": (f"h_{k}", "dmh", lo, hi) for k, (_, _, lo, hi) in fu.DMH_PUERTOS.items()}
    s["q_yacyreta_out"] = ("q_yacyreta_out", "ina_a5", *fu.INA_DIARIAS["q_yacyreta_out"][2:])
    s |= {"q_itaipu": ("q_itaipu_out", "ons", 0, 60000), "q_itaipu_in": ("q_itaipu_in", "ons", 0, 60000)}
    return s | {f"q_{k}": (f"q_af_{k}", "ons", 0, 60000) for k in fu.ONS_AFLUENTES} | {k: (k, "ons", 0, 20000) for k in fu.ONS_POSTOS.values()}


def lecturas(ins):
    """{clave: ({día: valor}, mínimo, máximo)}. Solo lecturas de un día entero: las sueltas con hora no son el dato del día."""
    out = {}
    for k, (de, fuente, lo, hi) in series().items():
        s = ins["series"].get(de) or {}
        if s.get("source") == fuente:
            out[k] = {t: v for t, v in s["points"] if len(t) == 10}, lo, hi
    for k, v in (ins.get("lluvia_afluentes") or {}).get("medida", {}).items():
        out[f"r_{k}"] = v, 0, C["lluvia_maxima_mm"]
    return out


def corrido(d, n):
    return (date.fromisoformat(d) + timedelta(days=n)).isoformat()


def dudoso(k, d, v, bueno, leido, lo, hi, hasta):
    """Por qué no se puede creer, o None. bueno(k, d): lo que ya está en la historia. leido(k, d): eso, o lo que dice hoy la fuente."""
    if not isinstance(v, (int, float)) or not lo <= v <= hi:
        return "fuera de rango"
    p, vecinos = k[2:], ["h_" + x for x in C["vecinos"].get(k[2:], [])] if k[0] == "h" else []
    if k[0] == "r" or k[0] == "q" and p not in C["caudal_veces"]:
        return None  # un día de lluvia no se parece al de al lado, y el río Grande cambia de golpe por las compuertas: solo rango
    lejos = (lambda x, lim: abs(v - x) > lim) if k[0] == "h" else lambda x, lim: max(v, x) > lim * min(v, x)

    def tramo(s, n):
        return [leido(s, corrido(d, i)) for i in range(1 - n, 1)]

    if k[0] == "h":
        n = C["quieto_dias"]
        if tramo(k, n) == [v] * n and any(len(x := [y for y in tramo(s, n) if y is not None]) > 1 and max(x) - min(x) >= C["quieto_vecino_m"] for s in vecinos):
            return "quieto mientras un vecino se mueve"
        x = tramo(k, C["copia_dias"])
        if None not in x and max(x) - min(x) >= C["copia_movido_m"]:
            for s in vecinos:
                if None not in (y := tramo(s, C["copia_dias"])) and max(e := [i - j for i, j in zip(x, y)]) - min(e) <= .0101:
                    return "copia de un vecino"
    despues = [leido(k, corrido(d, i)) for i in (1, 2, 3)]
    if None not in despues and corrido(d, 3) <= hasta:  # con los tres días de después ya se sabe si fue un pico suelto
        cerca = sorted(x for x in [*tramo(k, 4), *despues] if x is not None)
        return "pico suelto" if lejos(cerca[len(cerca) // 2], SALTO.get(p, SALTO["otros"]) if k[0] == "h" else 1.5 * C["caudal_veces"][p]) else None  # una maniobra de la represa que dura un día es real
    antes = next((x for i in (1, 2, 3) if (x := bueno(k, corrido(d, -i))) is not None), None)
    if antes is None:
        return "sin lecturas cerca para comparar"
    if lejos(antes, C["salto_dia_m"][p] if k[0] == "h" else C["caudal_veces"][p]):
        return "salto"
    if p in C["contra_vecinos_m"] and k[0] == "h":
        hoy, puertos = date.fromisoformat(d), {p, *(x for op in completar.configuracion().get(p, []) for x in op["with"])}
        alt = {q: {hoy - timedelta(days=i): leido("h_" + q, corrido(d, -i)) for i in range(q == p, 8)} for q in puertos}
        x = completar.deducir(alt, p, hoy)
        if x and x["days"] == 1 and abs(x["value"] - v) > C["contra_vecinos_m"][p]:
            return "no coincide con los vecinos"
    return None


def sumar(viejo, ins, base, ahora):
    """viejo: lo ya sumado. base: {clave: (primer día, valores originales)}. Los originales no se cambian nunca; lo sumado sigue a la fuente hasta que queda firme."""
    dias = {d: dict(v) for d, v in viejo.get("days", {}).items()}
    revisado, dudas, hoy = list(viejo.get("revised", [])), {(x["series"], x["date"]): x for x in viejo.get("doubtful", [])}, ahora.astimezone(ART).date()
    hasta, L = (hoy - timedelta(days=1)).isoformat(), lecturas(ins)  # hoy no terminó

    def original(k, d):
        i = (date.fromisoformat(d) - date.fromisoformat(base[k][0])).days if k in base else -1
        return base[k][1][i] if 0 <= i < len(base[k][1]) else None

    def bueno(k, d):
        return x if (x := original(k, d)) is not None else dias.get(d, {}).get(k)

    def leido(k, d):
        x = bueno(k, d)
        x = L[k][0].get(d) if x is None and k in L and d <= hasta else x
        return x if isinstance(x, (int, float)) else None

    for k, (pts, lo, hi) in L.items():
        if k not in base:
            continue
        for d in sorted(x for x in pts if base[k][0] <= x <= hasta):
            v, ya = pts[d], bueno(k, d)
            if ya is not None and not (isinstance(v, (int, float)) and abs(v - ya) > {"h": .005, "q": 1, "r": .15}[k[0]]):
                continue
            motivo = dudoso(k, d, v, bueno, leido, lo, hi, hasta)
            if ya is None:
                if motivo:
                    dudas[k, d] = {"series": k, "date": d, "value": v, "reason": motivo, "seen": dudas.get((k, d), {}).get("seen", hoy.isoformat())}
                else:
                    dias.setdefault(d, {})[k] = v
                    dudas.pop((k, d), None)
                continue
            firme = original(k, d) is not None or (hoy - date.fromisoformat(d)).days > C["firme_dias" if k[0] != "r" else "lluvia_firme_dias"]
            fila = {"series": k, "date": d, "was": ya, "now": v, "applied": not firme and not motivo}
            if fila["applied"]:
                dias[d][k] = v
            if fila["applied"] or fila not in [{c: x[c] for c in fila} for x in revisado]:
                revisado.append({**fila, "seen": hoy.isoformat()})
    return {"nota": NOTA, "days": {d: dict(sorted(v.items())) for d, v in sorted(dias.items())},
            "doubtful": sorted(dudas.values(), key=lambda x: (x["date"], x["series"])), "revised": sorted(revisado, key=lambda x: (x["date"], x["series"], x["seen"]))}


def texto(x):
    """Un renglón por día: cada día nuevo agrega un renglón y el commit queda chico."""
    j = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    dias = ",\n".join(f"{j(d)}:{j(v)}" for d, v in x["days"].items())
    lista = lambda v: "[" + ",\n".join(map(j, v)) + "]"  # noqa: E731
    return f'{{"nota":{j(x["nota"])},\n"days":{{\n{dias}\n}},\n"doubtful":{lista(x["doubtful"])},\n"revised":{lista(x["revised"])}}}\n'


def main(ahora=None):
    a, q, ll = pasado.alturas(False), pasado.caudales(False), pasado.lluvia(False)
    base = {f"h_{k}": (a["from"], v) for k, v in a["levels"].items()} | {"q_yacyreta_out": (a["from"], a["yacyreta_m3s"])} | {f"q_{k}": (q["from"], v) for k, v in q["flow"].items()} | {f"r_{k}": (ll["from"], v) for k, v in ll["rain"].items()}
    viejo = pasado.diario()
    nuevo = sumar(viejo, json.loads((D / "insumos.json").read_text("utf-8")), base, ahora or datetime.now(ART))
    p, t = D / pasado.DIARIO, texto(nuevo)
    json.loads(t)
    if not p.exists() or p.read_text("utf-8") != t:
        tmp = p.with_suffix(".tmp")
        tmp.write_text(t, "utf-8")
        tmp.replace(p)  # si se corta a la mitad, queda entero el de antes
    n = sum(len(v) for v in nuevo["days"].values()) - sum(len(v) for v in viejo.get("days", {}).values())
    print(f"Pasado: {n} datos nuevos, {len(nuevo['doubtful'])} dudosos, {len(nuevo['revised'])} que la fuente cambió. Último día: {max(nuevo['days'], default='ninguno')}")
    for x in nuevo["doubtful"]:
        print("DUDOSO", x)


if __name__ == "__main__":
    main()
