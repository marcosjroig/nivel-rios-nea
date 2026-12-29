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

Esos son los viajes del agua por el río. Los de la lluvia son más largos y se midieron aparte: ver "Control de la lluvia".

## Curva altura-caudal de Corrientes
Pares que publica el INA, 2023 a 2026. A 8,27 m, cada 1.000 m³/s más suben unos 18 cm. Por encima de 8,27 m se extrapola. No incluye histéresis.

## La cuenta del pronóstico
Una por ciudad, en `scripts/lluvia.py`. Se ajusta con `scripts/calibrar_lluvia.py` y queda en `data/modelo_lluvia.json`.

**Qué estima.** Cuánto cambia la altura del puerto a 1, 2, 3, 5, 7, 10, 14, 16, 21 y 30 días. Entre esos días va una línea. También a 45 y 60, pero solo para saber qué tan lejos queda la bajada: no se muestra una altura.

**Con qué.** Altura y cambios de los últimos días en ese puerto y en los vecinos; altura del otro río; lluvia caída en los afluentes en los últimos 120 días y lluvia que falta caer; época del año, y El Niño con el atraso con que se publica. En Corrientes y Paso de la Patria hay además un término de freno: cuánto pesa que los dos ríos vengan altos a la vez.

**Cómo aprende.** Regresión con penalización (ridge). Los días con el río alto pesan cuatro veces más, y cada temporada, de julio a junio, pesa igual, aunque una haya tenido 200 días altos y otra 10.

**Cómo se prueba.** Se para en cada día de río alto y estima con una cuenta que no vio esa temporada ni las dos vecinas. No conoce la lluvia que venía: usa lo típico del mes, con o sin El Niño. Es una prueba más dura que la página, que sí usa la lluvia prevista.

### Error antes y después
Corrientes, en los mismos días desde 2000, en cm:

| Días | Antes | Ahora |
|---|---|---|
| 3 | 9,8 | 6,3 |
| 7 | 22,4 | 18,2 |
| 14 | 43,3 | 41,1 |
| 30 | 56,1 | 52,1 |

"Antes" es la cuenta publicada hasta el 29/12/2026. La misma comparación en las otras ciudades:

| Ciudad | 3 días | 7 días | 14 días | 30 días |
|---|---|---|---|---|
| Paso de la Patria | 9,8 → 9,5 | 24,2 → 22,5 | 53,4 → 50,2 | 75,4 → 70,7 |
| Itatí, sobre 6,5 m | 19,0 → 10,6 | 42,8 → 27,5 | 80,4 → 62,0 | 95,3 → 80,9 |
| Clorinda, sobre 6 m | 8,5 → 4,2 | 19,5 → 10,2 | 36,9 → 22,5 | 67,2 → 53,0 |

En Clorinda la comparación es de antes de sumar la cuenta de río alto, que baja un poco más el error (ver "La parte que aprende sola").

En Formosa, a 7 días: 7,1 → 5,3. A 45 días la cuenta nueva es **peor** en Corrientes (61,6 → 66,6). Es otra razón para no mostrar una altura después del día 30.

Error de la cuenta de hoy en todos los días sobre la marca de evacuación, desde 1981 (Formosa desde 2006, y con los días a menos de un metro de la marca):

| Días | Corrientes | Paso de la Patria | Itatí | Clorinda | Formosa |
|---|---|---|---|---|---|
| 1 | 3 | 3 | 4 | 2 | 2 |
| 3 | 7 | 9 | 11 | 4 | 3 |
| 7 | 18 | 20 | 30 | 7 | 8 |
| 10 | 28 | 34 | 49 | 10 | 10 |
| 14 | 45 | 48 | 66 | 16 | 12 |
| 16 | 49 | 49 | 72 | 20 | 14 |
| 30 | 76 | 76 | 78 | 36 | 50 |
| Días probados | 523 | 539 | 354 | 1.912 | 539 |
| Temporadas | 12 | 15 | 13 | 23 | 8 |

**Corrección.** Una versión anterior de este documento daba 55 cm como error de Clorinda a 7 días en esta crecida. Ese número era sin el tope de 3 desvíos, pero el programa lo aplicaba también a lo que ya había subido el río: lo publicado erraba más. El tope quedó solo para la lluvia. En Clorinda, en esta crecida, aplicarlo también al río lleva el error a 7 días de 47 a 65 cm.

### Clorinda: aprender solo de días de río alto
Con el río a menos de 1,5 m de la marca, o más alto, la cuenta de Clorinda aprende solo de días así. El corte de 1,5 m lo elige la prueba sin ver la temporada que se examina (`scripts/aprendizaje_banco.py`). Error en 3.724 días de 34 temporadas:

| Días | Con todos los días | Solo con río alto | En esta crecida |
|---|---|---|---|
| 3 | 5,1 | 5,1 | 15 → 14 |
| 7 | 12,7 | 12,3 | 52 → 47 |
| 14 | 28,4 | 26,9 | 166 → 149 |
| 30 | 64,5 | 61,5 | sin casos |

En las otras cuatro ciudades se probó y no baja el error (Formosa, a 14 días: de 17,0 a 21,2). No se usa.

### Por qué queda corta en esta crecida
A 7 días, en esta crecida, erró 25 cm en Corrientes y 47 en Clorinda. No es solo la lluvia: aun sabiendo la que cayó, Clorinda erra 38 cm a 7 días y 123 a 14. En Clorinda el río ya pasó el máximo de 1983. No encontramos una corrección que mejore esta crecida sin empeorar las otras.

## Cuánto acierta
`scripts/medir_certeza.py` escribe `data/certeza.json`. Tarda cerca de un minuto.

**Cómo se mide.** De los errores de las otras temporadas sale el margen donde caen 8 de cada 10. Después se mira cuántas veces la realidad cayó dentro, en la temporada que no se usó. El margen se calcula aparte para el río sobre la marca, cerca de la marca y más abajo.

| Ciudad | Qué días | 1 a 7 | 8 a 16 | 17 a 30 | Punto más alto no superado |
|---|---|---|---|---|---|
| Corrientes | Todos | 84 % | 82 % | 77 % | 80 % |
| Corrientes | Con el Paraguay alto | 77 % | 76 % | 82 % | 70 % |
| Corrientes | Esta crecida | 72 % | 79 % | 99 % | 100 % |
| Paso de la Patria | Todos | 82 % | 81 % | 78 % | 81 % |
| Paso de la Patria | Con el Paraguay alto | 78 % | 84 % | 82 % | 76 % |
| Paso de la Patria | Esta crecida | 82 % | 94 % | 100 % | 100 % |
| Itatí | Todos | 83 % | 78 % | 80 % | 80 % |
| Itatí | Con el Paraguay alto | 85 % | 83 % | 80 % | 66 % |
| Itatí | Esta crecida | 73 % | 87 % | 100 % | 100 % |
| Clorinda | Todos | 86 % | 85 % | 77 % | 80 % |
| Clorinda | Esta crecida | 58 % | 49 % | 0 % | sin medir |
| Formosa | Todos | 87 % | 80 % | 73 % | 80 % |
| Formosa | Esta crecida | 58 % | 33 % | sin medir | sin medir |

**El margen en esta crecida.** Se abre con los errores que ya se pudieron comprobar en ella. Hasta el 29/12/2026 se miraba cada plazo por separado, y a 10 o 14 días todavía no había casos para comprobar: el margen quedaba angosto. Ahora crece por lo menos en proporción a los días. Acierto en esta crecida:

| Ciudad | 7 días | 14 días | Ancho medio a 7 días, todos los años |
|---|---|---|---|
| Corrientes | 48 → 56 % | 90 → 85 % | 58 → 63 cm |
| Paso de la Patria | 72 → 91 % | 77 → 96 % | 70 → 73 cm |
| Itatí | 83 → 83 % | 89 → 89 % | 107 → 110 cm |
| Clorinda | 21 → 29 % | 0 → 29 % | 40 → 45 cm |
| Formosa | 29 → 29 % | sin casos | 45 → 50 cm |

La fila de Clorinda ya tiene también la cuenta que aprende solo con el río alto. En los otros años el acierto sigue cerca de 80 %. En Formosa, a 7 días, el margen de hoy ya cubre los errores medidos (hasta 46 cm hacia arriba en 9 de cada 10 de los 7 días comprobados). Acertó pocas veces porque los errores fueron creciendo y cada día solo se conocían los anteriores. Abrirlo hasta el error más grande se probó y no subía ese acierto.

El porcentaje de la página es el menor de los que corresponden, redondeado para abajo. Son pocas temporadas: en Corrientes, a 30 días, el 79 % puede estar entre 69 y 89. Lo peor fue 1982/83: a 30 días acertó 54 % en Corrientes y 24 % en Paso de la Patria, y el río quedó más alto que lo calculado.

### Chance de que baje para una fecha
Sale de los errores del nivel más bajo alcanzado hasta cada día. "Dijo" y "pasó" son porcentajes, también en temporadas que la cuenta no vio.

| Ciudad | Qué | Dijo 1 a 3 de cada 10 | Dijo 4 a 6 | Dijo 7 a 9 | Días | Temporadas |
|---|---|---|---|---|---|---|
| Corrientes | Baja un metro | dijo 20, pasó 32 | dijo 50, pasó 60 | dijo 83, pasó 90 | 1292 | 27 |
| Corrientes | Baja de la marca | dijo 19, pasó 21 | dijo 51, pasó 46 | dijo 87, pasó 86 | 590 | 13 |
| Paso de la Patria | Baja un metro | dijo 21, pasó 30 | dijo 51, pasó 58 | dijo 83, pasó 90 | 1208 | 25 |
| Paso de la Patria | Baja de la marca | dijo 20, pasó 16 | dijo 50, pasó 55 | dijo 87, pasó 89 | 619 | 16 |
| Itatí | Baja un metro | dijo 20, pasó 26 | dijo 50, pasó 55 | dijo 85, pasó 91 | 863 | 21 |
| Itatí | Baja de la marca | dijo 21, pasó 24 | dijo 49, pasó 55 | dijo 87, pasó 91 | 441 | 14 |
| Clorinda | Baja un metro | dijo 19, pasó 29 | dijo 48, pasó 56 | dijo 76, pasó 85 | 3710 | 34 |
| Clorinda | Baja de la marca | dijo 22, pasó 29 | dijo 50, pasó 51 | dijo 80, pasó 81 | 2187 | 25 |

En las cuatro ciudades se separan 15 puntos o menos. Con chances bajas suele quedarse corta: pasa un poco más seguido que lo que dice. En los cuatro El Niño fuertes, en Corrientes, bajar un metro: dijo 32 y pasó 31; bajar de la marca: dijo 53 y pasó 51. En esta crecida: 38 y 38; 65 y 71. En Formosa hay 1 o 2 temporadas por grupo: no se muestra.

**"Casi no baja"** (menos de medio metro en 30 días). En general está bien medido, pero en los El Niño fuertes, en Corrientes, dijo 27 y pasó 46. La página lo avisa al lado.

### La frase de cada ciudad
`scripts/medir_frase.py` mide cuántas veces se cumplió "seguiría sobre la marca de evacuación por lo menos hasta tal día". El día es el anterior a que la chance de bajar llegue a 1 de cada 10. Entre paréntesis, las temporadas:

| Ciudad | Todos los años | Paraguay alto | El Niño fuertes | Esta crecida | Días probados |
|---|---|---|---|---|---|
| Corrientes | 95 % (8) | 92 % (5) | 91 % (4) | 100 % (1) | 262 |
| Paso de la Patria | 94 % (8) | 91 % (5) | 92 % (4) | 100 % (1) | 295 |
| Itatí | 80 % (7) | 76 % (6) | 65 % (4) | 100 % (1) | 129 |
| Clorinda | 87 % (20) | — | 87 % (3) | — | 1563 |
| Formosa | 85 % (4) | — | 94 % (1) | — | 185 |

- En Corrientes la frase abarca 12 días en promedio, y 23 en Clorinda.
- **Itatí** no llega: en los El Niño fuertes se cumplió 65 %. Ahí va la altura a 7 días, que acertó 82 % en todos los años y 83 % en esta crecida.
- **Se probó avanzar más,** hasta una chance de 2 o 3 de cada 10. Se gana cerca de un día y se acierta menos: en Corrientes baja de 91 a 84 y a 50 %; en Paso de la Patria, de 91 a 70 y a 65 %. No se puso.
- **También se probó elegir ese tope** dentro del entrenamiento. Pidiendo 80 % al elegir, en temporadas no vistas quedaba entre 72 y 84 %. El valor fijo es más simple y acierta más.
- **"No llegaría a la marca",** con el río por debajo: en los El Niño fuertes no se cumplió lo suficiente. No se puso.

### ¿Se achicó el rango de fechas?
Con los mismos días y el mismo horizonte de 120 días que la cuenta anterior:

| Corrientes | Anterior | Ahora | Si se supiera la lluvia |
|---|---|---|---|
| Baja un metro (281 días, 11 temporadas) | 67 días de ancho, acierta 44 % | 36 días, 95 % | 26 días, 96 % |
| Baja de la marca (79 días, 4 temporadas) | 44 días, 79 % | 16 días, 93 % | 14 días, 86 % |
| Baja un metro, con el río sobre 7 m (67 días, 3 temporadas) | 75 días, 87 % | 54 días, 98 % | 27 días, 94 % |

O sea: más angosto y acierta más. Con el río sobre 7 m, la mitad del ancho que queda es por no saber cuánto va a llover. En Clorinda, en cambio, el rango quedó más ancho (bajar de la marca: de 46 a 74 días) porque el anterior acertaba solo 65 %; ahora acierta 77 %.

En la réplica de la cuenta anterior, los días 1 a 7 usan solo la parte de lluvia, no la mezcla con caudales.

## La parte que aprende sola
Es lo que en inglés se llama *machine learning*. Acá es sencillo: la computadora mira miles de días pasados, compara lo que se sabía ese día con lo que hizo el río después, y ajusta cuánto pesa cada dato. No opina ni entiende el río: repite lo que vio.

**Qué miró.** Corrientes: 6.241 días de 44 temporadas desde 1981. Paso de la Patria 5.813, Itatí 4.007, Clorinda 10.225 (5.124 con el río alto), Formosa 1.854 desde 2006.

**De dónde sale cada dato**

| Dato | Fuente | Atraso |
|---|---|---|
| Altura de los ríos | INA, una por día desde 1981 | 1 día |
| Lluvia que cayó | NASA POWER, por satélite, desde 1981 | unos días; se completa con Open-Meteo |
| Lluvia prevista | Open-Meteo, hasta 16 días | del día |
| El Niño | NOAA, índice ONI | unos 50 días, y la prueba lo respeta |

### Cómo se probó cada cuenta
`scripts/aprendizaje_banco.py`. Todas pasan por la misma prueba:
- Se saca la temporada que se examina **y las dos vecinas**.
- Lo que cada cuenta tenga para elegir se elige sin ver esa temporada.
- No se conoce la lluvia que venía. Se repite con la lluvia que **se preveía** ese día.
- Cada temporada pesa igual. "Ruido" es que, al cambiar al azar qué temporadas entran, la mejora no aparece en 9 de cada 10 sorteos.

**Corrientes, sobre 6 m** (1255 días, 27 temporadas). Error en cm. Entre paréntesis, si la diferencia es mayor que el ruido:

| Cuenta | 7 días | 16 días | 30 días | Esta crecida, a 7 y 16 días |
|---|---|---|---|---|
| Suponer que el río no se mueve | 53,8 | 101,3 | 142,9 | 60 y 118 |
| **La cuenta común** | 16,8 | 44,5 | 64,3 | 25 y 86 |
| La misma, eligiendo cuánto frenar | 16,6 | 44,4 | 64,5 | 25 y 85 |
| Descarta datos que no aportan (elastic net) | 16,5 | 43,1 (mejor) | 63,5 | 26 y 92 |
| **Aprende solo de días altos** | 17,1 | 44,5 | 64,3 | 28 y 86 |
| Árboles de decisión (boosting) | 18,0 | 45,6 | 72,2 (peor) | 32 y 112 |
| La común más árboles sobre su error | 16,5 | 44,5 | 65,9 | 26 y 99 |
| Días parecidos (proceso gaussiano) | 15,6 (mejor) | 46,3 | 69,0 | 27 y 103 |
| Red neuronal chica | 17,4 | 45,5 | 64,3 | 26 y 104 |

**Clorinda, sobre 5 m** (3686 días, 33 temporadas). Error en cm. Entre paréntesis, si la diferencia es mayor que el ruido:

| Cuenta | 7 días | 16 días | 30 días | Esta crecida, a 7 y 16 días |
|---|---|---|---|---|
| Suponer que el río no se mueve | 23,5 | 54,8 | 97,8 | 135 y 316 |
| **La cuenta común** | 12,6 | 33,0 | 64,1 | 52 y 200 |
| La misma, eligiendo cuánto frenar | 12,6 | 32,8 | 63,8 | 52 y 201 |
| Descarta datos que no aportan (elastic net) | 12,5 | 32,5 | 63,6 | 56 y 204 |
| **Aprende solo de días altos** | 12,3 (mejor) | 30,9 (mejor) | 60,8 (mejor) | 47 y 181 |
| Árboles de decisión (boosting) | 12,2 | 31,7 | 63,6 | 69 y 231 |
| La común más árboles sobre su error | 12,0 (mejor) | 31,2 (mejor) | 61,7 | 58 y 222 |
| Días parecidos (proceso gaussiano) | 12,2 | 31,2 | 62,2 | 56 y 199 |
| Red neuronal chica | 12,7 | 33,0 | 65,0 | 64 y 215 |

En Corrientes, "solo días altos" da casi igual que la común porque la prueba, al poder elegir, casi siempre siguió con todos los días. Obligándola a usar solo los altos, erra más.

### Qué quedó y qué no
- **Quedó** la cuenta de río alto **en Clorinda**, y en Asunción, que la copia. Hasta 3 días da lo mismo; desde 7 gana. En 1982/83, 1997/98 y 2015/16 queda pareja. En esta crecida, a 7 días, de 52 a 47 cm; a 16, de 200 a 181: sigue quedando muy corta.
- Es una mejora chica: 2 % a 7 días y 6 % a 16. Con la lluvia que se preveía (9 temporadas) mejora parecido, de 18,3 a 17,8 cm a 10 días, pero ahí no se distingue del ruido.
- Se eligió entre ocho cuentas mirando estos mismos años: la mejora real puede ser algo menor que la medida. Hay que volver a medirla cuando termine esta crecida.
- **No quedó** la de río alto en Corrientes, Paso de la Patria, Itatí ni Formosa: a 30 días erra entre 5 y 12 cm más.
- **No quedaron** los árboles, los vecinos parecidos, la red ni las mezclas. En Corrientes algunas ganan 1 o 2 cm a 7 o 10 días y después pierden, sobre todo con el río sobre 7 m: a 16 días los días parecidos erran 59 cm y la común 49. En 1982/83, a 30 días, los árboles erraron 112 cm y los días parecidos 164; la común, 102. No saben estirar lo aprendido a un río más alto que el que vieron. En Clorinda la mezcla con árboles también gana un poco, pero en esta crecida erra más (58 contra 47 cm a 7 días).
- **Por qué no alcanza con un motor más grande:** hay miles de días, pero solo 12 temporadas sobre 7 m en Corrientes. Lo que más falta es saber la lluvia que viene: con ella el error a 30 días bajaría de 66 a 44 cm.

### Datos que se buscaron para mejorarla
| Fuente | Qué es | Resultado |
|---|---|---|
| NOAA GEFS, pronósticos guardados | La lluvia que se preveía cada día, 2000 a 2019 y desde 2023. Público | **Sirve para probar.** Muestra que usar la lluvia prevista baja el error (sección siguiente) |
| ONS, caudales de ríos | Iguazú, Tibagi, Chopim, Ivaí, Piquirí y otros, por día. Datos abiertos, 1 o 2 días de atraso | No baja el error: igual o hasta 2,6 cm peor a 21 y 30 días |
| ERA5 | Lluvia de un modelo europeo, a 1 grado, hasta enero de 2023 | No baja el error; en Clorinda empeora |
| Pluviómetros de NOAA (GHCN-Daily) | 38 útiles cerca de los afluentes. Dominio público | Casi todos se cortan en agosto de 2025: solo sirven para controlar |
| Pluviómetros de NOAA (GSOD) | Resumen diario mundial | Sin datos de 2026 en la copia pública |
| CMORPH y PERSIANN | Lluvia por satélite | Salen con meses de atraso: no sirven para el día |
| INA, más estaciones | Confluencia, Andresito, Isla del Cerrito | Empiezan en 2006: muy pocas crecidas |

**Lo que haría falta,** por orden: pluviómetros al día en Paraguay, caudal de sus afluentes, y probar Porto Murtinho y Ladário.

### El Paraguay río arriba (29/12/2026)
La DMH de Paraguay publica una altura por día. Se bajaron Concepción, Rosario y Asunción desde 1981, y Alberdi, que empieza en 1988. Error medio en cm, cada temporada pesa igual, sin mirar la temporada que se prueba ni las vecinas, con el río sobre la marca o a menos de un metro. Entre paréntesis, esta crecida:

| Clorinda (3.724 días, 34 temporadas) | 3 días | 7 días | 14 días | 30 días |
|---|---|---|---|---|
| Cuenta anterior | 5,1 (14) | 12,3 (47) | 26,9 (149) | 61,5 |
| Con Concepción | 3,9 (15) | 8,2 (36) | 17,4 (97) | 45,1 |
| **Con Concepción, Asunción y Rosario** | **3,5 (13)** | **7,5 (34)** | **16,7 (95)** | **44,6** |

| Formosa (539 días, 8 temporadas) | 3 días | 7 días | 14 días | 30 días |
|---|---|---|---|---|
| Cuenta anterior | 2,9 (9) | 6,3 (27) | 17,0 | 62,8 |
| **Con Concepción, Asunción y Rosario** | **2,8 (7)** | **5,7 (24)** | **11,6** | **49,7** |

- En Clorinda mejora en casi todas las temporadas: 33 de 33 a 7 y a 14 días, 27 de 33 a 30. En Formosa son solo 7 temporadas: a 3 días da lo mismo.
- **Alberdi no entró:** solo, en Clorinda erra igual o más.
- **Control:** con las alturas de Concepción y Asunción un día atrasadas, en Clorinda a 7 días erra 8,1 y a 14, 17,6. La mejora no depende de tener el dato del mismo día.
- **En esta crecida sigue quedando corta:** 34 cm de error a 7 días y 95 a 14, casi todo porque el río subió más.
- Se eligió mirando estos mismos años: la mejora real puede ser algo menor.
- Si falta un puerto, se vuelve a la cuenta anterior, con su propio acierto medido.

### Problemas encontrados en los datos
- Corrientes tiene 37 días sin lectura desde 1981 (26 en enero de 2010); Clorinda, 319; Formosa, 99 desde 2006. Los huecos largos no se completan.
- Había saltos de 1 m de un solo día en Clorinda (2002, 2006, 2008) y Formosa (2008, 2009, 2012): errores de carga, ya borrados.
- La lluvia de la NASA en Paraguay, comparada con ERA5, sube desde 2001 por cambios de satélite. No se corrigió: ninguna de las dos es la verdad.
- Los 236 mm del 19/12/2026 en el centro de Paraguay son un error de lugar y de cantidad: los pluviómetros de la DMH dan unos 70 mm entre el 18 y el 19 ahí, y 106 el 19 más al norte, donde la NASA puso 4. Sumada toda la cuenca, coinciden (ver "Control de la lluvia").

### Cuándo rehacerla
Una vez por año, después de la crecida (julio), o si cambia una fuente: `bajar_historia.py`, `bajar_alturas.py`, `calibrar_lluvia.py`, `medir_certeza.py`, y las pruebas. No lo hace el programa solo: un dato malo podría torcer la cuenta sin que nadie lo vea.

## La lluvia prevista
- La de Open-Meteo llega al día 16 en los 14 afluentes.
- **Ayuda.** Con pronósticos guardados de 2000 a 2019 (`scripts/aprendizaje_prevista.py`; GEFS, el modelo de la NOAA; 519 días altos y 10 temporadas en Corrientes), usarla baja el error de 15,7 a 14,3 cm a 7 días, de 30,8 a 25,7 a 10 y de 44,0 a 33,0 a 14. En Clorinda, de 13,4 a 12,2 a 7 días y de 20,1 a 18,3 a 10. Con Corrientes sobre 7 m no mejora.
- **Hasta dónde acierta.** La correlación con lo que llovió es de 0,55 a 0,8 en la primera semana, de 0,1 a 0,45 entre los días 8 y 11, y casi nula desde el 12.
- Acercarla a lo típico a medida que pasan los días no bajó el error. Se deja como viene.
- **Dato dudoso.** El 19/12/2026, en el centro de Paraguay, la NASA marca 236 mm y Open-Meteo 29. Cambiar uno por otro mueve Corrientes 2 cm o menos, Clorinda 4 o menos y Formosa 8 a 30 días. Se deja el de siempre y se avisa.
- La lluvia de la NASA en el alto Pilcomayo cae de 1.850 a 650 mm por año desde fines de 1997, por un cambio de satélite. No se comparan esos años con los de ahora.

## Control de la lluvia (29/12/2026)
### ¿De verdad llovió 1,7 veces lo normal en Paraguay?
Sí. Lluvia del 1/10 al 26/12/2026, en mm:

| Cuenca | Pluviómetros DMH | MERGE (Brasil) | NASA | Normal (NASA) |
|---|---|---|---|---|
| Norte de Paraguay | 1.112 | 939 | 711 | 475 |
| Chaco | 649 | 539 | 622 | 378 |
| Centro (Manduvirá) | 704 | 708 | 969 | 504 |
| Tebicuary | 927 | 617 | 926 | 496 |
| Grupo `paraguay_arriba` | 772 | 660 | 688 | 427 |

- La DMH publica sus estaciones automáticas por día. Se usaron las que midieron toda la temporada, sin las que marcan casi cero al lado de vecinas mojadas. El Chaco tiene pocas.
- En nueve estaciones con datos viejos (NOAA GHCN, 1991-2020) la NASA marca en promedio 15 % menos que el pluviómetro. Con eso corregido, esta temporada fue 1,68 veces lo normal en los pluviómetros y 1,63 en la NASA; en las cinco de Asunción para arriba, 1,86 y 1,51.
- **Día por día la NASA no es confiable** (correlación 0,5 con el pluviómetro). A 3 días, 0,77; por mes, 0,87.
- Los datos de la NASA de diciembre salen de otro producto (GEOS-IT) hasta que publica el definitivo (MERRA-2). Se corrigen solos: se vuelven a bajar los últimos 135 días.
- Sin negativos, sin días repetidos y sin huecos: solo faltan los dos últimos días, que es el atraso normal.
- Usar los pluviómetros o MERGE en vez de la NASA movería hoy Corrientes 7 cm o menos y Clorinda 10 o menos a 30 días.

### ¿Cuánto acierta la lluvia prevista?
Error medio en mm contra lo que cayó, según la NASA. NOAA: 1.053 corridas de 2021 a 2026. Europeo: 516, de 2024 a 2026. El renglón "normal" es suponer lo típico del mes. Promedio de los 14 afluentes, mismos días para los tres servicios:

| Días | NOAA | Europeo | Promedio de los dos | Correlación del promedio |
|---|---|---|---|---|
| 1 a 3 | 6,5 | 7,0 | **5,9** | 0,75 |
| 4 a 7 | 10,2 | 10,9 | **9,5** | 0,67 |

Contra lo normal del mes, solo la NOAA, todos sus días: 1 a 3, 6,1 contra 9,4; 4 a 7, 9,8 contra 11,5; **8 a 15, 21,7 contra 18,0: ahí es peor que lo normal**. Correlación 0,64, 0,51 y 0,24. El detalle de cada zona queda en `data/prob_lluvia.json` (`medido`). Donde menos acierta es en el alto Pilcomayo y el Bermejo; donde más, en Misiones e Iguazú.

**Open-Meteo, el que muestra la página, no se pudo medir:** el 29/12 rechazó los pedidos por exceso (429). Se midieron los modelos que él mismo junta. Desde ahora se guarda una foto por día.

### La chance de lluvia
`scripts/medir_lluvia.py`. Una sola receta para todas las zonas: milímetros previstos y frecuencia histórica de la época. Cada temporada se prueba con la receta de las otras. Brier: más bajo es mejor.

| Qué | Brier, historia sola | NOAA | Europeo | Promedio | Dijo y pasó (promedio) |
|---|---|---|---|---|---|
| 15 mm o más en 3 días | 0,181 | 0,107 | 0,100 | **0,095** | 3-2, 21-24, 49-48, 78-77, 96-93 |
| 50 mm o más en 3 días | 0,038 | 0,030 | 0,030 | **0,030** | 1-1, 19-21, 48-46, 76-64 |
| 15 mm o más en 7 días | 0,211 | 0,147 | 0,132 | **0,127** | 4-4, 21-24, 50-50, 79-77, 96-96 |
| 50 mm o más en 7 días | 0,128 | 0,095 | 0,092 | **0,089** | 3-3, 20-20, 48-47, 77-74, 94-91 |

- El Brier de la NOAA está medido con más temporadas: contra su propia historia (0,174; 0,036; 0,205; 0,121).
- Prueba aparte: la receta aprendida con la NOAA hasta febrero de 2024, usada en el promedio desde entonces, da 0,095 a 3 días. No depende de haber mirado esos años.
- "50 mm en 3 días" no se muestra donde casi nunca pasa y no le ganó a la historia (Pantanal, Paranaíba, Grande y otras).
- Son cuatro temporadas del modelo europeo. "Llovió" es el promedio de la zona según la NASA: en un barrio puede llover más.
- **¿Sirve que los servicios coincidan?** Poco. Entre NOAA y europeo, cuando coinciden aciertan poca, algo o mucha 85 % de las veces, y cuando no, 55 %. Pero si se espera lluvia, da casi igual: 54 y 51 %. Por eso la seguridad se dice con la chance y la diferencia solo se cuenta.

### Qué lluvia suponer después del día 16
Error de la altura a 30 días, en cm, sin mirar la temporada ni las vecinas (ni siquiera para la lluvia típica):

| Qué se supone | Corrientes | Paso de la Patria | Itatí | Clorinda | Formosa |
|---|---|---|---|---|---|
| **Lo normal con o sin El Niño (la de hoy)** | 67,2 | 73,2 | 77,7 | 44,9 | 50,3 |
| Lo normal de todos los años | 68,1 | 73,8 | 78,4 | 45,7 | 50,5 |
| Los El Niño fuertes (1,4 o más) | 69,4 | 76,1 | 82,0 | 44,7 | 49,9 |
| Mitad fuertes, mitad normal | 67,5 | 73,5 | 78,2 | 44,9 | 50,1 |
| Estirar la racha de los últimos 60 días | 67,8 | 74,8 | 79,3 | 45,4 | 49,6 |
| Saber la lluvia | 43,1 | 49,1 | 53,2 | 36,8 | 38,7 |

- **Nada le gana de forma pareja: se deja la de hoy.** Copiar los El Niño fuertes fue mucho peor en 2023/24 (131 contra 76 cm en Corrientes).
- Con pronósticos guardados para los días 1 a 15, el orden no cambia: Corrientes 53,2 la de hoy, 52,7 con lo normal, 57,0 con los fuertes.
- Acercar la prevista a lo típico con el peso medido (0,66 el día 1, 0,27 el 8, 0,05 el 15) baja el error en Itatí (62 a 57 cm a 16 días) y lo sube en Corrientes (40 a 44) y Paso de la Patria (46 a 50). No se puso.
- **Corrección:** la prueba publicada usa una lluvia típica que incluye la temporada examinada. Sacándola, el error a 30 días sube entre 0,3 y 1,7 cm. Es chico, pero la próxima medición tiene que hacerlo así.

### Cuánto tarda la lluvia en verse en el río
Respuesta del cambio diario del río a la lluvia de cada día anterior, 1981-2026; en Formosa desde 2006. Días en que ya llegó 10, 50 y 90 % de la suba:

| Lluvia en | Llega a | 10 / 50 / 90 % | La página decía |
|---|---|---|---|
| Paraguay, de Asunción para arriba | Asunción | 1 / 6 / 12 | 1 a 5 |
| | Clorinda | 1 / 7 / 13 | 1 a 5 |
| | Formosa | 3 / 9 / 15 | 2 a 7 |
| Paraguay, media y baja | Corrientes | 1 / 5 / 9 | 7 a 10 (supuesto) |
| Iguazú | Corrientes | 5 / 7 / 9 | 3 a 7 |
| | Paso de la Patria, Itatí | 4 / 6 / 9 y 8 | 3 a 7 y 3 a 5 |
| Misiones y este de Paraguay | Corrientes | 1 / 4 / 7 | 3 a 6 |

Separando 1981-2003 y 2004-2026 cambia 2 días o menos, salvo el comienzo en algún caso. En Posadas la altura la maneja la represa: el valor es orientativo.

### Las cuentas que usan lluvia, rehechas aparte
Con los datos del 29/12 y otro programa: lluvia de la temporada y de 7 días de los seis grupos, normales, puestos, lluvia de los 14 afluentes, humedad previa, m³/s por lluvia, y altura de Corrientes y Clorinda a 3, 7, 14, 16 y 30 días. **Todo dio igual** (a 30 días hasta 5 cm de diferencia, que es el suavizado de la curva). Se encontró y corrigió:
- la zona "Río Paraguay" de Formosa, Clorinda y Asunción tenía un punto en el Tebicuary y otro al lado de Formosa: ahora hay una zona propia, `paraguay_norte`;
- los tiempos de llegada de la tabla de arriba;
- un día sin dato contaba como 0 mm en la lluvia de 3 y 5 días y en las sumas de la temporada.

Si no cayera una gota en 16 días, a 30 días Corrientes estaría 105 cm más abajo que con la prevista. Usar la NOAA en vez de Open-Meteo los primeros 7 días la baja 12 cm; usar MET Noruega la sube 4.

### Las fuentes, una por una
| Fuente | Qué da | ¿Confiable? |
|---|---|---|
| Open-Meteo, prevista | mm por punto, 16 días. La que usa la página | **Con reparos:** sin medir. El 29/12 daba 70 mm a 3 días en Corrientes; MET Noruega 63, SMN 26 y NOAA 15. Limita los pedidos |
| Open-Meteo, últimos 5 días | Lluvia pasada de un modelo | **Con reparos:** en Asunción, del 15 al 28/12, 67 mm; tres pluviómetros, 146 |
| Open-Meteo, probabilidad de hoy | % por punto | **Con reparos:** no hay cómo probarla todavía |
| NASA POWER | Lluvia diaria desde 1981. Atraso de 2 a 3 días | **Sí** para cuencas y semanas; **no** para un día y un lugar |
| NOAA GFS (NOMADS) | mm, 16 días, recorte de 2 kB | **Sí** a 7 días |
| MET Noruega | mm por punto, unos 9 días | **Sí** a 7 días. Pide identificarse con un contacto: hoy responde sin él, puede dejar de hacerlo |
| SMN, pronóstico de 5 días | mm cada 3 horas en estaciones | **Con reparos:** es oficial y anda, pero no guarda los viejos y no se puede medir |
| ONI (NOAA) | Índice de El Niño | **Sí,** con unos 50 días de atraso que la prueba respeta |
| DMH Paraguay, estaciones automáticas | mm medidos por día | **Sí para controlar,** quitando estaciones trabadas. No separa "no llovió" de "no midió" |
| CPTEC MERGE (Brasil) | Satélite más pluviómetros, mapa diario | **Sí para controlar.** Exige una librería pesada |

Direcciones:
- NOAA: `nomads.ncep.noaa.gov/cgi-bin/filter_gfs_0p50.pl` (GRIB2 simple; se lee en Python puro).
- MET Noruega: `api.met.no/weatherapi/locationforecast/2.0/compact?lat=&lon=` (JSON; hasta 20 pedidos por segundo).
- SMN: `ssl.smn.gob.ar/dpd/zipopendata.php?dato=pron5d` (texto en ZIP).
- DMH: `www.meteorologia.gov.py/precipitacion-automatica/data.php?fecha=AAAA-MM-DD` (JSON).
- MERGE: `ftp.cptec.inpe.br/modelos/tempo/MERGE/GPM/DAILY/AAAA/MM/` (GRIB2).
- Las muestras para las pruebas están en `tests/lluvia/`.

Miradas y no usadas:
- **INMET y CPTEC (previsión por ciudad) y DMH (pronóstico):** solo texto o un ícono, sin milímetros.
- **ECMWF directo y WRF del SMN en Amazon:** archivos que exigen librerías pesadas. El europeo ya llega por MET Noruega.
- **SIMEPAR:** no permite lectura automática (403). Hay que pedirles los datos. Las estaciones del instituto del agua de Paraná (IAT, 342 activas o no en la lista) sí salen por la ANA: `telemetriaws1.ana.gov.br/ServiceANA.asmx/DadosHidrometeorologicos?codEstacao=&dataInicio=&dataFim=`.
- **GruMA (UFSM):** certificado autofirmado y sin datos para leer; habría que escribirles.
- **`ws.smn.gob.ar`** contestó 503 y **`www.smn.gob.ar`** 403.

## Lo que se probó y no se puso
`python scripts/comparar_cuentas.py` repite las que se pueden cambiar con un parámetro (menos de un minuto). Las demás se probaron una vez, al hacer la cuenta.

| Qué | Resultado |
|---|---|
| Caudales de la ONS, Itaipú y Yacyretá en la cuenta | No baja el error cuando ya están los puertos vecinos |
| Lluvia de cada afluente por separado | No baja el error contra la lluvia por grupos |
| Afluente por afluente en m³/s, con embalses y retardo | No baja el error |
| Estimar el caudal y pasarlo a altura | No baja el error |
| Suelo mojado, lluvia al cuadrado, subida por lluvia | No bajan el error |
| Corregir con lo que se erró estos días | Empeora en el Paraná; en Clorinda, de 13,9 a 13,6 a 7 días: casi nada |
| Tope de 3 desvíos también a la subida del río | Empate en otros años; peor en esta crecida en Clorinda y Formosa |
| Lluvia de los afluentes del Paraguay en Itatí | Empeora: ese río desemboca más abajo |
| Tebicuary en Clorinda y Formosa | Empate. Desemboca unos 45 km más abajo de Formosa: no se pone |
| Historia de crecidas parecidas, desde el pico | No baja el error |
| Días del pasado parecidos a hoy | No baja el error |
| Entrenar con todos los días, o con lluvia de ERA5 | No baja el error |

## Las series y sus escalas
- Alturas diarias del INA desde 1981; Formosa desde 2006. Sobre 7 m en Corrientes hay 12 temporadas: 1983, 1984, 1987, 1990, 1992, 1997, 1998, 1999, 2014, 2016, 2024 y 2027 (cada una lleva el año en que termina).
- **Escalas viejas:** la diferencia media entre puertos vecinos cambia entre −0,29 y +0,34 m a lo largo de los años, sin escalones. No hay señal de que se haya movido un cero, pero no lo confirmó ningún organismo.
- Hay lecturas en 86 a 100 % de los días de cada lustro. En Itá Ibaté, 73 % entre 2015 y 2019.
- El INA publicó el 29/12/2026 la lectura del 28: el atraso que supone la prueba es el real.
- La curva altura-caudal y los márgenes del balance (`calibracion.json`) se ajustaron antes y no tienen un script que los repita. No entran en el pronóstico de altura.

## Otras ciudades
**Posadas.** Sin pronóstico propio: está sobre el lago de Yacyretá y su altura no muestra relación con el caudal de Itaipú (correlación menor a 0,06). Se muestra la altura de hoy, con un margen de 21 cm a 7 días y 33 a 30, que es cuánto se movió el lago otras veces. En los últimos 60 días acertó 52 a 64 %: se muestra ese número.

**Asunción.** Toma los cambios esperados en Clorinda, alineados por fecha. Los tiempos de llegada marcados "aprox." son supuestos, intermedios entre los medidos en puertos vecinos.

## Qué hace el río cuando llueve o crece cada afluente
`scripts/impacto_afluentes.py`. Los 5 días más lluviosos de cada afluente desde 1981 (1 % mayor). Se mide cuánto cambió el río contra lo típico del mes, en qué día fue máximo y en qué parte de los casos subió más de 10 cm. **Es lo que pasó, no cuánta agua puso cada uno:** en más de 9 de cada 10 lluvias fuertes del Iguazú, Ivaí, Misiones, Apa y Tebicuary también llovía mucho en otro afluente.

| Afluente | Lluvia en 5 días | Corrientes | Clorinda |
|---|---|---|---|
| Paranaíba | 100 mm | 58 cm a 32 días (66 %) | 11 cm a 6 días (51 %) |
| Grande | 114 mm | 64 cm a 34 días (73 %) | 12 cm a 27 días (52 %) |
| Tietê | 103 mm | 63 cm a 28 días (61 %) | 24 cm a 18 días (59 %) |
| Paranapanema | 108 mm | 97 cm a 11 días (77 %) | 24 cm a 34 días (61 %) |
| Ivaí y Piquirí | 126 mm | 131 cm a 11 días (91 %) | 53 cm a 24 días (72 %) |
| Iguazú | 139 mm | 135 cm a 9 días (98 %) | 28 cm a 12 días (61 %) |
| Misiones y este de Paraguay | 131 mm | 114 cm a 8 días (87 %) | 44 cm a 22 días (70 %) |
| Alto Paraguay y Pantanal | 77 mm | 17 cm a 39 días (54 %) | 35 cm a 28 días (62 %) |
| Apa, Aquidabán, Ypané y Jejuí | 110 mm | 62 cm a 18 días (72 %) | 117 cm a 18 días (90 %) |
| Chaco | 89 mm | 40 cm a 12 días (61 %) | 91 cm a 32 días (74 %) |
| Centro de Paraguay (Manduvirá) | 131 mm | 70 cm a 9 días (79 %) | 87 cm a 23 días (79 %) |
| Tebicuary | 129 mm | 79 cm a 7 días (80 %) | 67 cm a 18 días (78 %) |
| Pilcomayo (alto) | 80 mm | 20 cm a 38 días (52 %) | 28 cm a 33 días (55 %) |
| Bermejo | 93 mm | 36 cm a 37 días (57 %) | 6 cm a 14 días (43 %) |

Por caudal oficial (ONS, desde 2000), subidas de 5 días (2 % mayores):

| Río | Subida | Corrientes |
|---|---|---|
| Itaipú | 4900 m³/s | 116 cm a 6 días (93 %) |
| Paranaíba | 1800 m³/s | 22 cm a 17 días (57 %) |
| Grande | 1500 m³/s | 19 cm a 16 días (53 %) |
| Tietê | 1100 m³/s | 23 cm a 14 días (55 %) |
| Paranapanema | 2300 m³/s | 64 cm a 15 días (72 %) |
| Iguazú | 3700 m³/s | 102 cm a 9 días (86 %) |

Con 50 a 60 % de los casos el resultado casi no se distingue de la casualidad.

## Lluvia a centímetros
1. Humedad previa: `API(d) = 0,9 · API(d−1) + lluvia(d)`.
2. Coeficiente de escorrentía entre un mínimo y un máximo por cuenca, según la humedad previa.
3. `ΔQ = coeficiente × lluvia de 5 días × superficie ÷ duración`.
4. `ΔQ` pasa a cm **solo** con la curva de Corrientes.

Superficies, coeficientes y duración son supuestos de orden de magnitud (`calibracion.json`, sección `rain`). Parte de esa lluvia ya está en el río, por eso los cm no se suman entre cuencas. Con el Paraguay sobre evacuación la página avisa "es un cálculo aproximado", por el efecto tapón.

La lluvia local no se traduce a cm del río: afecta a los desagües.

## Alertas
- **Cauce:** contra los niveles de alerta y evacuación del propio puerto.
- **Desagües:** contra la cota de reflujo de Mendoza y Costanera (7,92 m), informada por el Municipio. Falta un enlace al documento.
