# Método

## Reglas
- Entre puertos se comparan **caudales** (m³/s) corridos por el tiempo de viaje. Nunca metros de escalas distintas.
- Si falta un dato, se informa cuál. No se inventa.
- Orden de confianza: medición o parte oficial, después cálculo propio, después prensa.
- Un dato de más de 36 h se marca como viejo y se sigue mostrando. Son 36 y no 24 porque el INA publica una lectura por día, la de las 00:00, y la carga hacia el mediodía.

## Balance de un embalse
`Q_salida = Q_turbinado + Q_vertido`  
`dV/dt = Q_entrada − Q_salida`

## Balance por residuo
`R(t) = Q_salida(t) − Σ Q_entrada_i(t − viaje_i)`

| Tramo | Entradas | Margen (1 desvío histórico) |
|---|---|---|
| Entrada a Yacyretá | Itaipú y Andresito, 24 h antes | ±1.200 m³/s |
| Corrientes | Yacyretá 72 h antes y Paraguay en Clorinda | ±880 a ±4.240 m³/s según la altura |

**Límite conocido.** El 28/12/2026 el balance de Corrientes da −13.000 m³/s. Sobre 6,50 m el promedio histórico es −2.700 con desvío 4.240, así que esta diferencia es excepcional. Causas posibles: agua extendida en los bañados, flujo por fuera del cauce, o la curva de Clorinda, que salta de 6.946 a 9.312 m³/s entre el 14 y el 15/12 con solo 33 cm de suba. La página avisa que no cierra.

## Tiempos de viaje
Correlación de los cambios diarios de caudal, 2000 a 2026, contra Corrientes:

| Desde | Máxima correlación | Ventana usada |
|---|---|---|
| Yacyretá | 3 a 4 días | 3 a 4 días |
| Itaipú | 4 a 5 días | 3 a 6 días |
| Iguazú (Andresito) | 3 a 5 días | 3 a 7 días (los picos de 2014 y 2023 tardaron 6 a 7) |
| Paraguay (Clorinda) | sin pico claro, respuesta difusa | hasta 5 días |

La ventana de 7 a 10 días para la lluvia de la cuenca del Paraguay es un **supuesto**, no sale de esta calibración.

## Curva altura-caudal de Corrientes
Pares que publica el INA, 2023 a 2026. A 8,27 m, cada 1.000 m³/s más suben unos 18 cm. Por encima de 8,27 m se extrapola. No incluye histéresis.

## Estimación a 7 días
Regresión lineal sobre los cambios recientes de caudal en Corrientes, Yacyretá, Itaipú y Andresito y de altura en Formosa. El resultado, en caudal, se pasa a altura con la curva. Ajustada con 2000-2018 y probada con 2019-2026. Los coeficientes finales usan los datos hasta noviembre de 2026.

Error típico (RMSE, cm):

| Días | Prueba 2019-2026 | Solo crecidas (más de 6 m) | Suponer que no cambia, en crecidas |
|---|---|---|---|
| 1 | 8 | 7 | 13 |
| 3 | 15 | 16 | 34 |
| 5 | 26 | 21 | 53 |
| 7 | 36 | 33 | 69 |

En diciembre de 2026 a 7 días el error fue 47 cm y quedó corta en promedio 12 cm. El margen que se muestra es 1,28 veces el peor de los tres errores (aproximadamente 80%). No usa lluvia pronosticada: si llueve fuerte, va a quedar corta.

## Otras ciudades
**Formosa y Clorinda.** Regresión sobre los *cambios* de altura de cada escala (nunca alturas mezcladas) y el cambio en Corrientes, por el remanso. Ajustada con 2006-2018 y probada con 2019-2026. RMSE en crecidas, cm:

| Días | Formosa | Suponer que no cambia | Clorinda | Suponer que no cambia |
|---|---|---|---|---|
| 1 | 3 | 7 | 4 | 7 |
| 3 | 7 | 19 | 8 | 19 |
| 7 | 18 | 43 | 22 | 40 |

En la crecida de diciembre de 2026, a 7 días quedaron cortas en promedio 30 cm (Formosa) y 63 cm (Clorinda). El margen que se muestra ya lo tiene en cuenta.

**Posadas.** Sin pronóstico propio: está sobre el lago de Yacyretá y su altura no muestra relación con el caudal de Itaipú (correlación menor a 0,06).

**Itatí, Paso de la Patria y Asunción.** Toman los cambios esperados en el puerto vecino (Corrientes o Clorinda). Los tiempos de llegada marcados "aprox." son supuestos, intermedios entre los medidos en puertos vecinos.

## Cuándo baja
1. Primeros 7 días: la estimación de corto plazo. Si al día 7 todavía sube, la subida se prolonga frenándose al ritmo en que ya se venía frenando (10 días como máximo).
2. Después se usa la historia. `data/crecidas.json` guarda 78 crecidas desde 1970 (31 en Corrientes, 41 en Puerto Pilcomayo, 6 en Formosa) y cuánto bajó cada una día por día.
3. Se eligen las de pico parecido (a menos de 1,5 m; 8 como mínimo). Cada bajada se escala por cuánto estaba esa crecida sobre el nivel habitual, porque un río más alto baja más rápido.
4. En años de El Niño, las crecidas de El Niño cuentan triple.
5. Cada crecida da una fecha. Se muestra la del medio y el rango donde caen 6 de cada 10.

Prueba (`python scripts/backtest.py`), estimando cada crecida solo con las otras: error típico de 6 días en Corrientes (11 casos) y 16 días en Puerto Pilcomayo (25 casos). La fecha real cayó dentro del rango en 7 de 11 y 16 de 25. **Fallo importante:** en el verano de 1982/83, con El Niño fuerte, Corrientes tardó más de cinco meses y la cuenta daba semanas.

### Lluvia, afluentes y El Niño
`scripts/lluvia.py` estima el cambio de altura de 3 a 120 días a partir de la altura y su tendencia, la lluvia de los últimos 120 días en cada grupo de afluentes, la lluvia prevista, el índice de El Niño y, para Corrientes, la altura del Paraguay. Se calibra con `scripts/calibrar_lluvia.py` (1981-2026).

Prueba con cada crecida estimada sin sus propios años y **sin conocer la lluvia futura**. Error medio de la fecha de salida de evacuación, en días:

| Río | Crecidas | Solo historia | Solo lluvia | Combinado |
|---|---|---|---|---|
| Puerto Pilcomayo, todas | 22 | 23,3 | 33,7 | 19,5 |
| Puerto Pilcomayo, grandes | 10 | 33,0 | 21,5 | 21,5 |
| Corrientes, todas | 11 | 23,5 | 25,3 | 23,0 |
| Corrientes, grandes | 4 | 27,8 | 30,5 | 27,0 |

En Corrientes la lluvia mejora poco la fecha: son pocos casos y pesan 1982 y 1983. En 1982 y 2015, con El Niño fuerte y el río ya sobre evacuación a fines de diciembre, el río casi no bajó en 30 días. Por eso el rango de fechas se estira hasta incluir esos casos. Las reglas están en `REGLAS.md`.

Itatí y Paso de la Patria usan las bajadas de Corrientes, y Asunción las de Puerto Pilcomayo, por falta de historial propio. Se copian los cambios, no las alturas.

## Lluvia a centímetros
1. Humedad previa: `API(d) = 0,9 · API(d−1) + lluvia(d)`.
2. Coeficiente de escorrentía entre un mínimo y un máximo por cuenca, según la humedad previa.
3. `ΔQ = coeficiente × lluvia de 5 días × superficie ÷ duración`.
4. `ΔQ` pasa a cm **solo** con la curva de Corrientes.

Superficies, coeficientes y duración son supuestos de orden de magnitud (`calibracion.json`, sección `rain`). Parte de esa lluvia ya está en el río, por eso los cm no se suman entre cuencas. Con el Paraguay sobre evacuación se marca "alta incertidumbre, no lineal" por el efecto tapón.

La lluvia local no se traduce a cm del río: afecta a los desagües.

## Alertas
- **Cauce:** contra los niveles de alerta y evacuación del propio puerto.
- **Desagües:** contra la cota de reflujo de Mendoza y Costanera (7,92 m), informada por el Municipio. Falta un enlace al documento.
