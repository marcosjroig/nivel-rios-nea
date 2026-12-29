#!/usr/bin/env python3
"""¿Alguna variante de la cuenta erra menos que la que está en la página? Mismos días para todas, con el río sobre evacuación o a menos de un metro.
Necesita numpy y pandas. Tarda cerca de un minuto. No escribe nada: muestra el error medio en cm, donde cada temporada pesa igual.
Regla: si una variante no baja el error de forma pareja en las ciudades y los plazos, no se pone (REGLAS.md, sección 6)."""
import copy

import numpy as np

import calibrar_lluvia as C
import lluvia as W
import medir_certeza as M
from reglas import REGLAS

VER, LIBRE = (3, 7, 14, 30, 45), W.sin_tope


def variantes(ciudad):
    m = C.MODELO[ciudad]
    otra = lambda **k: {**copy.deepcopy(m), **k}  # noqa: E731
    yield "la de la página", m, {}
    yield "sabiendo la lluvia que iba a caer", m, {"lluvia": C.cayo}
    if m.get("paraguay"):
        yield "sin los puertos de Paraguay", {k: v for k, v in m.items() if k != "paraguay"}, {}
    yield "sin puertos vecinos (respaldo)", m, {"respaldo": True}
    if "aprende_rio_alto_m" in m:
        yield "aprendida con todos los días, no solo altos", {x: v for x, v in m.items() if x != "aprende_rio_alto_m"}, {}
    else:
        yield "aprendida solo con días de río alto", otra(aprende_rio_alto_m=1.5), {}
    yield "sin lluvia de los afluentes", otra(lluvia=[]), {}
    if m.get("frenado"):
        yield "sin el freno entre los dos ríos", otra(frenado=None), {}
    yield "tope de 3 desvíos también al río", m, {"libre": lambda c: c == "cst"}
    yield "sin ningún tope", m, {"libre": lambda c: True}
    yield "sin suavizar la curva", m, {"suaves": []}
    if ciudad in ("clorinda", "formosa"):
        yield "con el Tebicuary", otra(lluvia=["paraguay_medio", "pantanal"]), {}
    if m.get("caudales"):
        yield "sin los caudales de Brasil", {k: v for k, v in m.items() if k != "caudales"}, {}
    elif ciudad in ("corrientes", "paso_patria"):
        yield "con los caudales de Brasil", otra(caudales=C.MODELO["itati"]["caudales"]), {}
    if ciudad == "itati":
        yield "con la lluvia del Paraguay", otra(lluvia=["paraguay_medio", *m["lluvia"]]), {}


def main():
    suaves, tipica = REGLAS["suavizar_dias"], C.tipica
    for ciudad, m in C.MODELO.items():
        y, casos = C.H[ciudad], list(variantes(ciudad))
        d = np.array(y >= m["evac_m"] - 1)
        for _, v, op in casos:
            d &= C.matriz([c for c in W.nombres(v, op.get("respaldo", False)) if c[0] != "f"]).notna().all(axis=1).values
        Y, t, h = M.realidad(y, d), C.ANIO[d], y.values[d][:, None]
        q = t < M.ESTA
        print(f"\n{ciudad}: {d.sum()} días de {len(np.unique(t))} temporadas. Error a {', '.join(map(str, VER))} días; entre paréntesis, solo esta crecida")

        def fila(nombre, P):
            e = 100 * abs(Y - P)
            de = lambda k, z: M.por_temporada(e[z, k - 1], t[z]).mean()  # noqa: E731
            print(f"  {nombre:<34}", *(f"{de(k, q):6.1f}" + (f" ({de(k, ~q):3.0f})" if np.isfinite(e[~q, k - 1]).sum() >= 5 else "      ") for k in VER))

        for nombre, v, op in casos:
            W.sin_tope, REGLAS["suavizar_dias"], C.tipica = op.get("libre", LIBRE), op.get("suaves", suaves), op.get("lluvia", tipica)
            fila(nombre, M.caminos(v, W.nombres(v, True) if op.get("respaldo") else W.opciones(v)[0][1], d))
        W.sin_tope, REGLAS["suavizar_dias"], C.tipica = LIBRE, suaves, tipica
        fila("suponer que el río no se mueve", np.repeat(h, Y.shape[1], 1))


if __name__ == "__main__":
    main()
