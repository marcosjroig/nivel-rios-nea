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
| Corrientes | Yacyretá 72 h antes (96 h con Corrientes en 5,5 m o más) y Paraguay, con la altura de Formosa | ±780 a ±2.640 m³/s según la altura |

**Por qué no cerraba.** Hasta el 29/12/2026 este balance daba −13.000 m³/s. Ninguno de los dos caudales estaba medido: el de Corrientes y el de Clorinda salen de una curva altura-caudal, y las dos fallan con el río tan alto. La explicación y la corrección están en "La contraprueba". Desde entonces el Paraguay sale en toda la página de la altura de Formosa, no de Clorinda. Con eso el error del balance simple, sobre 6,5 m, baja de 2.533 a 1.945 m³/s (212 días desde 2006).

## Tiempos de viaje
Se miden en `scripts/medir_contraprueba.py` con los cambios diarios desde 2000: qué parte del cambio de abajo llega a cada atraso. No se cuentan los días que traen menos de una décima parte. Quedan en `data/contraprueba.json` (`travel`), y de ahí los toman la tabla, los textos y el reparto. El río cuenta como alto con 5,5 m o más en Corrientes.

| Desde | Corrientes, río bajo | Corrientes, río alto | Paso de la Patria, bajo / alto | Itatí, bajo / alto |
|---|---|---|---|---|
| Yacyretá | 2 a 5, sobre todo 3 | 3 a 7, sobre todo 4 | 2 a 4 / 2 a 7 | 2 a 4 / 2 a 5 |
| Itaipú | 3 a 7, sobre todo 4 | 4 a 8, sobre todo 5 a 7 | 2 a 6 / 4 a 8 | 2 a 5 / 3 a 7 |
| Iguazú, desde Salto Caxias | 3 a 7, sobre todo 5 | 4 a 8, sobre todo 5 y 6 | 2 a 7 / 4 a 7 | 2 a 6 / 3 a 7 |
| Paraguay (Clorinda) | difuso, 0 a 5 | difuso, 0 a 5 | 0 a 5 (supuesto) | no llega |

- Desde Andresito, donde se mide el caudal del Iguazú que muestra la página, sería un día menos. Medido ahí la respuesta es pareja, de 2 a 7 días: no se distingue bien.
- Las cuentas del pronóstico no usan estos días. El balance simple sí: con el río alto, tomar Yacyretá 4 días antes en vez de 3 baja su error de 2.211 a 1.935 m³/s (648 días).

**Desde que llueve** (`rain`): cambio diario de altura contra la lluvia de cada uno de los 15 días anteriores, desde 1981. Cuentan los días con un tercio o más del efecto del más fuerte. Antes eran supuestos.

| Región | Corrientes, bajo / alto | Paso de la Patria | Itatí | Clorinda | Formosa |
|---|---|---|---|---|---|
| Alto Paraná (Misiones) | 1 a 6 / 1 a 8 | 1 a 5 / 1 a 7 | 1 a 5 / 2 a 6 | | |
| Iguazú | 5 a 8 / 5 a 9 | 5 a 8 / 5 a 9 | 4 a 8 | | |
| Paraguay | 1 a 14 / 1 a 15 | | | 1 a 14 / 1 a 15 | 1 a 15 |

- La de Alto Paraná se midió con la lluvia de Misiones, donde están tres de los cuatro puntos de esa región. La que cae río arriba de Itaipú (Ivaí y Piquirí) tarda más: 6 a 15 días con el río alto.
- El desplegable "Cómo llegamos a esta conclusión" usa 6 días o más para la lluvia del Alto Paraná (Ivaí y Piquirí, los que llegan primero). Al principio usaba "1 a 8", que es la de Misiones: se corrigió el 30/12/2026. Para los afluentes de más arriba no está medido.
- La del Paraguay es floja y repartida: cerca de Asunción se nota en 1 a 5 días y la del norte después de 5 a 15. El final, día 15, es también el límite de la prueba.
- El tiempo hasta Posadas sigue siendo un supuesto: el lago lo maneja la represa.

## Curva altura-caudal de Corrientes
Hasta 6,5 m, los pares que publica el INA (2023 a 2026). Más arriba, la suma de los ríos que llegan (ver "La contraprueba"). A 8,27 m, cada 1.000 m³/s más suben unos 9 cm; con la curva publicada daban 18, el doble. No entra en el pronóstico de altura: solo cambia el caudal que se muestra y los "cm que podría subir por la lluvia".

## La contraprueba
`scripts/contraprueba.py` hace la cuenta; `scripts/medir_contraprueba.py` la ajusta, la mide y escribe `data/contraprueba.json` (medio minuto). Todo error es de temporadas que la cuenta no vio, sin las dos vecinas. Los tiempos de viaje y los cortes de alarma sí se midieron con todos los años juntos.

### Los 9.600 m³/s que sobraban
| Dato del 28/12/2026 | ¿Medido? | Qué se encontró |
|---|---|---|
| Yacyretá, 34.200 | Sí, por la represa | **No hay motivo para dudar.** Escondiéndola, los vecinos dan 34.300 ± 2.600; del 24 al 27/12 también coinciden. La EBY había previsto 36.000 de entrada para el 27/12 y el INA cargó 36.100, pero es el mismo origen: no cuenta como prueba aparte. Además, a Corrientes no llega el agua de hoy sino la de 3 a 7 días antes: unos 37.100 |
| Corrientes, 38.075 | No: sale de la altura | **Corta.** Pasa en todas las crecidas de más de 7 m. Lo más probable es que no cuente el agua que corre por el valle, fuera del cauce; no encontramos un documento que lo diga |
| Paraguay en Clorinda, 13.496 | No: sale de la altura | **Probablemente alta.** La curva salta de 6.946 a 9.312 en un día, con 33 cm de suba. A la misma fecha Formosa, más abajo, da unos 9.400 |

**Prueba de la curva de Corrientes.** Suma de los ríos (Yacyretá, o Posadas antes de la represa, más el Paraguay) menos el caudal según la altura, en m³/s:

| Altura | Días (temporadas) | Curva publicada: error medio | La nuestra, sin ver esa temporada |
|---|---|---|---|
| 5 m (medio metro arriba y abajo) | 2.455 (44) | 1.485 | 1.367 |
| 6 m (medio metro arriba y abajo) | 1.304 (38) | 1.331 | 1.175 |
| 7 m (medio metro arriba y abajo) | 521 (21) | 2.051 | 1.587 |
| 8 m (medio metro arriba y abajo) | 198 (7) | 3.375 | 1.877 |
| 9 m (medio metro arriba y abajo) | 39 (3) | 8.265 | 2.727 |

La suma de los ríos es también lo que se usó para ajustar la nuestra (en otras temporadas); lo único de afuera es un dato publicado. El 23/6/1983, con 8,97 m, un trabajo del CONICET da 58.000 m³/s (lo leímos en un buscador, no en el original). La curva publicada da 45.450; la nuestra, sin ver 1983, 53.200; la suma de los ríos, 56.100.

Con la misma altura, un río que sube lleva más agua que uno que baja: a 7 m, unos 3.800 m³/s más por cada metro subido en 3 días. Está en la cuenta.

**El 28/12, con cuentas que no vieron esta crecida:** por la altura, 45.500; por los ríos, 37.100 + 8.500 = 45.600. Cierra. Que dé casi exacto es en parte suerte: el margen es de ±2.300.

### Cuánto pone cada río
- **Paraguay** = 1,05 × caudal de Formosa + 428 − 566 por cada metro de Corrientes sobre 5 m. El último término es el freno (remanso) del Paraná. Lo que se suma después de Formosa son el Tebicuary y el Bermejo.
- **Paraná** = lo que soltó Yacyretá, con el viaje medido.
- Las tres medidas (altura, Paraná y Paraguay) no cierran nunca exactas. La diferencia se reparte según cuánto suele errar cada una.
- **Margen.** Se comparó con los caudales que Recursos Hídricos calcula en Itatí y Puerto Bermejo. La página no los lee, porque llegan con meses de atraso; Puerto Bermejo sí se usó, junto con el balance, para ajustar el Paraguay. En temporadas no vistas, 77 a 81 % quedó adentro:

| Con Corrientes sobre 5,5 m | Margen (8 de cada 10) | Error medio | Días |
|---|---|---|---|
| Total | ±5,0 % | — | 633 |
| Paraná | ±7,8 % | 1.300 m³/s | 965 |
| Paraguay | ±21 % | 890 m³/s | 644 |

Sobre 7 m el Paraná da 1.800 m³/s más que Itatí en promedio. No sabemos cuál de los dos se corre: el margen lo cubre.

**Días de viaje:** ver "Tiempos de viaje".

**El cambio en 7 días.** Por la altura y por los ríos da distinto en 5,1 % del caudal o menos, 8 de cada 10 veces. Si el cambio total es menor, no se dice quién lo causó.

### Deducir un dato que falta
Se esconde todo lo que publicó la represa y se compara. Error medio en m³/s:

| Yacyretá escondida | Más de 20.000 m³/s (710 días) | Más de 28.000 (131) | Esta crecida (88) |
|---|---|---|---|
| Itaipú, Iguazú y alturas de Itá Ibaté e Itatí hasta 2 días después | 660 (2,6 %) | 1.073 | 1.176 |
| Lo mismo, con las alturas del día | 1.147 (4,7 %) | 1.547 | 1.519 |
| Solo Corrientes menos el Paraguay, al revés | 1.260 (5,0 %) | 2.026 | 1.284 |
| Solo Itaipú e Iguazú | 1.797 (7,4 %) | 2.125 | 1.924 |
| Repetir el dato de ayer | 998 | 1.411 | 1.027 |
| Repetir el de hace 3 días | 2.657 | 3.893 | 2.547 |
| Repetir el de hace 7 días | 4.711 | 7.421 | 4.920 |

| Itaipú escondida | Más de 18.000 m³/s (347 días) | Más de 24.000 (33) | Esta crecida (88) |
|---|---|---|---|
| Altura de Puerto Iguazú, Iguazú y Yacyretá después | 1.039 (5,0 %) | 1.040 | 1.092 |
| Solo Puerto Iguazú e Iguazú | 1.143 | 1.215 | 1.059 |
| Repetir el dato de ayer / de hace 3 / de hace 7 días | 790 / 1.765 / 3.204 | 855 / 2.096 / 5.079 | 1.151 / 2.105 / 3.513 |

- **Si falta un solo día, repetir el de ayer yerra parecido o menos.** Deducir gana cuando el dato falta varios días o está mal hace rato.
- Con Yacyretá escondida en toda la crecida, el Paraná del reparto erra 623 m³/s con Corrientes sobre 5,5 m (580 días) y 878 sobre 7 m (105 días): 2,5 y 2,7 %.

### Dudar de lo publicado
"No cierra" exige que **dos testigos que no comparten datos** digan lo mismo: para Yacyretá, lo que largaron Itaipú y el Iguazú, y las alturas de Itá Ibaté e Itatí. Cada corte es la diferencia que un testigo solo supera 1 de cada 20 días.

| | Yacyretá | Itaipú |
|---|---|---|
| Cortes de los dos testigos | 20 % y 21 % | 19 % y 24 % |
| Falsas alarmas, todos los días | 1,1 % | 1,1 % |
| Falsas alarmas en crecida | 1,2 % | 0,3 % |
| En esta crecida, desde octubre | 1 de 88 | 1 de 87 |
| Ve un dato con una cifra de menos | 100 % | 100 % |
| Ve un 30 % de menos, en crecida | 78 % | 69 % |
| Ve un 30 % de más, en crecida | 82 % | 85 % |
| Ve un 15 % de menos, en crecida | 3 % | 3 % |
| Ve un número congelado hace 5 días, si ya está más de 20 % corrido | 80 % | 84 % |

- Un error de 15 % no se ve: bajar el corte traería muchas falsas alarmas.
- Yacyretá repite el mismo número 3 días seguidos en 2,7 % de los días con el río quieto de verdad. Por eso repetir solo no alcanza: además tienen que haberse movido los vecinos (12 a 14 %).
- **Al Iguazú le falta un segundo testigo.** La altura de Puerto Iguazú sigue más a Itaipú. Solo se avisa si falta o es imposible, y se deduce con Andresito (error de 15 %).
- El Paraguay no se vigila: si falta Formosa se usa Clorinda, con el margen 1,5 veces más ancho (ese 1,5 es un supuesto).
- Yacyretá no publicó 32 de los 678 días con Corrientes sobre 5,5 m desde 2000. Itaipú, 1.

### Revisión de las cuentas viejas
- **Afluentes.** El Tebicuary y el Bermejo ya no figuran en Formosa, Clorinda ni Asunción: desembocan más abajo. Los datos lo confirman, porque el Paraguay en su desembocadura lleva más agua que en Formosa.
- **La región de lluvia** de Formosa, Clorinda y Asunción tenía un punto en el Tebicuary (26,6° S). Corregido: ahora hay una zona propia (`paraguay_norte`).
- **Los tiempos de viaje eran fijos** (3 a 4 días desde Yacyretá, 3 a 6 desde Itaipú) y algunos supuestos. Quedaban cortos con el río alto. Ahora son medidos y cambian con la altura.

### Control de los datos y las cuentas (29/12/2026)
**Alturas.** Las diarias del INA son iguales a las del puesto (45 días, sin una diferencia). Contra la estación automática, que es otro aparato, se apartan en promedio 1 cm en Corrientes, 8 en Formosa, 6 en Clorinda y 4 en Itatí; el peor día, 28 cm. No hay días faltantes ni saltos imposibles. Paso de la Patria, Itá Ibaté y Asunción no tienen una segunda lectura para comparar.

**Yacyretá con lo de arriba.** Lo que entra menos Itaipú y el Iguazú del día anterior da siempre positivo, con 4.500 m³/s en el medio. El 14/12 saltó a 13.300: coincide con las lluvias de Misiones y no se repitió.

**Récords.** Las series completas del INA confirman 1983 en Corrientes (9,02 m, desde 1901), Paso de la Patria (9,54, desde 1956), Itatí (10,13, desde 1912) y Clorinda (9,22, desde 1910). El de Asunción, 9,01, figura en la prensa. **El de Formosa, 10,73, no se pudo confirmar:** esa serie del INA empieza en 2006.

**El pronóstico, rehecho aparte.** Un programa que no usa nada de `scripts/` da lo mismo en las cinco cuentas propias, con 5 mm de diferencia como mucho, y las mismas chances en los tres puertos del Paraná. Que dé lo mismo dice que está bien calculado, no que acierte.

**¿Tiene sentido?** En el Paraná, sí: a 14 días bajaría unos 50 cm en Corrientes, y en otros años, con el río así de alto, el cambio fue casi siempre de −157 a +68 cm. En Corrientes, la chance de bajar 1 m en 30 días (4 de cada 10) es prudente: con el Paraguay así de alto pasó en 7 de cada 10, pero en 1983 casi nunca.

**Clorinda y Formosa: con reparos, puede dar de más.** La cuenta suma 74 cm en Clorinda y 1,32 m en Formosa hasta el 11 de enero. Tres señales en contra:
- Concepción ya baja, 14 cm en el último día. Otras cinco veces con Concepción bajando y Clorinda subiendo sobre 7 m, faltaban entre 8 y 31 cm. En Formosa, con el río muy alto, hay un solo caso: faltaban 95.
- Desde el 19/12 la cuenta de Clorinda viene diciendo de más en todos los días probados: 45, 60 y 71 cm a 7 días.
- El INA espera que Clorinda llegue a su punto más alto en poco tiempo.

A favor: Concepción superó por un metro su propio récord, así que esos casos no alcanzan para descartarla. Se probó corregir con lo que la cuenta erró 3 y 5 días antes: en otros años no mejora en ninguna de las cinco cuentas de forma pareja. No se cambió.

## La prueba hacia atrás (30/12/2026)
`scripts/medir_1998.py`, `data/prueba_1998.json`. La cuenta de producción, sin tocar, puesta en cada día de otras crecidas. Pesos, lluvia típica, alturas del medio, topes y márgenes se rehacen sin esa temporada ni las vecinas. Lluvia medida y caudales con 2 días de atraso. Borrando todo lo posterior a tres días de prueba, da lo mismo. **Puede ser algo optimista:** los puertos y cortes se eligieron mirando también estas crecidas.

Error medio en cm con **lluvia típica**; al lado, el mejor de los dos métodos simples ("igual que hoy" y "sigue al ritmo de 3 días"). Formosa no tiene datos antes de 2006.

| A 7 / 14 / 30 días | Todas las crecidas | 1998 | 1982-83 | 1992 | 2015-16 | Esta crecida |
|---|---|---|---|---|---|---|
| Corrientes | 19·58 / 42·96 / 69·142 | 23·39 / 58·62 / 112·115 | 20·39 / 57·68 / **126·98** | 19·43 / 43·63 / 83·113 | 21·38 / 42·65 / 89·115 | 28·53 / 60·84 / 102·128 |
| Paso de la Patria | 24·65 / 53·107 / 75·168 | 27·43 / 65·68 / 122·125 | 24·46 / 73·80 / **156·116** | 21·51 / 48·74 / 89·125 | 25·42 / 48·72 / 97·125 | 34·62 / 71·99 / 115·151 |
| Itatí | 27·77 / 60·139 / 80·199 | 36·50 / **79·75** / 133·134 | 37·60 / 93·101 / **177·141** | 30·62 / 64·89 / 104·122 | 30·47 / 56·76 / 102·128 | 40·67 / 80·107 / 119·171 |
| Clorinda | 8·17 / 20·42 / 45·98 | 12·20 / 28·47 / 71·108 | 10·13 / 23·36 / 46·74 | 7·10 / 19·27 / 70·82 | 11·19 / 25·42 / 63·94 | 26·42 / 78·111 / 276·303 |
| Asunción | 10·17 / 23·42 / 47·100 | 13·20 / 29·46 / 71·106 | 12·14 / 26·38 / 50·78 | 7·11 / 20·29 / 75·89 | 11·18 / 25·41 / 64·97 | 32·40 / 87·108 / 293·319 |
| Formosa | 8·13 / 12·31 / 53·103 | sin datos | sin datos | sin datos | 8·14 / 19·35 / 66·102 | 16·33 / 50·102 / **192·190** |

En **negrita**, donde perdemos. En "todas", cada temporada pesa igual y le ganamos a los dos métodos en 2 de cada 3 temporadas o más, en todas las ciudades y plazos.

- **1998 a 30 días casi no le ganamos a "igual que hoy" en el Paraná.** Con la lluvia que cayó de verdad (el techo) el error baja de 112 a 47 cm en Corrientes: lo que falta es saber la lluvia.
- **Antes del máximo fallamos más.** Con el río subiendo en 1998, a 14 días en Corrientes erramos 80 cm y nos quedamos 65 cortos; el mejor método simple, 63. Bajando, 37 contra 56.
- **La fecha del máximo, 7 días antes:** de 4 crecidas, en Corrientes 3 con el día justo y una 3 días después. En Clorinda erró 9, 5, 9 y 2 días. **14 días antes no sirve en Corrientes:** en las 4 dijo que el máximo era ese día o en una semana.
- **Peor fallo:** Corrientes 117 cm a 7 días, 261 a 30; Itatí, 192 y 358. En 1983, con los días de río bajo antes de la crecida, 221 a 7 días.
- **Cuántas veces cayó en el rango que prometía 80, a 7 días:** todas, 83 a 88. **En esta crecida, menos:** Corrientes 66, Paso 75, Itatí 69, Clorinda 52, Asunción 43, Formosa 62. Está más alta que todo lo medido y se quedó corta.
- **Con la lluvia pronosticada de verdad, esta crecida** a 7 / 14 días: Corrientes 23 / 34, Paso 27 / 38, Itatí 31 / 49, Clorinda 25 / 68, Asunción 30 / 77, Formosa 15 / 49. En 2015-16 el pronóstico cambió poco.
- **1998 aprendiendo solo de lo anterior a julio de 1996:** casi igual (Corrientes 22 a 7 días y 58 a 14). La cuenta no depende de haber visto lo que vino después.
- **La cuenta más simple (respaldo)** erra más en 1998 a 7 días en todas: 25 contra 23 en Corrientes, 17 contra 12 en Clorinda. A 14 y 30 días en Corrientes erra un poco menos.
- **Rosario con la escala corrida:** sacando esos tramos, todas las crecidas y 1998 cambian 1 cm o menos. No se toca.
- **Días sin probar** por falta de una lectura: 71 en Corrientes, Paso e Itatí en 2015-16; 27 en 1992. Itatí en 1998 va sin caudales de Brasil, que empiezan en 2000. La NASA cambia de escala entre 1997 y 2001.

**2026 con río bajo** (1/1 al 14/10, aparte, no entra en la nota): a 7 días Corrientes 37 contra 37, Paso 39 contra 40, **Itatí 51 contra 45**, Clorinda 19 contra 28, Asunción 21 contra 29, Formosa 25 contra 28. Con río bajo casi no le ganamos a los métodos simples en el Paraná.

### La primera versión contra la de hoy
La del commit a10590c, con sus propios números, en los mismos días de río alto y sin lluvia prevista en ninguna. Esa versión había visto esos años; la de hoy no. **1983, 1992 y 1998 no se pueden comparar:** pedía Formosa, Itaipú y Andresito, que no tienen datos.

| Error en cm, primera → hoy | Desde 2006: 7 días | 14 días | Esta crecida: 7 días | 14 días |
|---|---|---|---|---|
| Corrientes | 33 → 20 | 54 → 40 | 32 → 28 | 85 → 62 |
| Paso de la Patria | 43 → 26 | 72 → 47 | 39 → 34 | 90 → 70 |
| Itatí | 60 → 27 | 106 → 51 | 53 → 40 | 99 → 82 |
| Clorinda | 20 → 8 | 45 → 20 | 51 → 26 | 137 → 78 |
| Asunción | 22 → 10 | 50 → 25 | 55 → 32 | 146 → 87 |
| Formosa | 11 → 6 | 29 → 12 | 18 → 16 | 71 → 50 |

- **Donde la primera era mejor o igual:** en 2015-16 a 10 y 14 días en el Paraná (Corrientes 32 contra 37 a 14 días), que ella había visto. A 30 días en Corrientes desde 2006: 67 contra 74. En esta crecida, Itatí a 1 y 3 días (14 contra 18 a 3) y Paso a 3 (igual).

## Las causas, una por una (30/12/2026)
`scripts/medir_razones.py`. % de los días / % con cada temporada pesando igual, en temporadas que la cuenta no vio.

| Causa | Otras temporadas | Esta crecida | Sin mirar la causa: otras / esta |
|---|---|---|---|
| A 10 días llegaría menos agua de Yacyretá | 96 / 98 (354 días, 19 temporadas) | 88 (34 días) | 78 / 53 |
| A 10 días llegaría menos agua de Itaipú | 95 / 98 (144 días, 10) | 100 (16 días) | 63 / 85 |
| Iguazú en crecida (hoy no lo está) | 91 / 94 (272 días, 18) | 75 (60 días) | 89 / 68 |
| **Iguazú como hoy** | 67 / 74 (2.986 días, 27) | **39** (108 días) | — |
| En 7 días Clorinda subiría menos que en los 7 anteriores | 92 / 93 (799 días, 45) | 4 días, en octubre | 74 / 66 |
| Asunción, lo mismo | 93 / 94 (734 días, 45) | 3 días | 74 / 62 |
| Formosa, lo mismo | 86 / 89 (549 días, 21) | 100 (10 días, río bajo) | 74 / 60 |

- **La primera medida de Yacyretá no servía:** miraba lo que suelta a 7 días, que llega tarde para la fecha, y la condición (Itaipú e Iguazú bajando) sumaba 4 puntos de 100. Con el corte en 20.000 esta crecida daba 59.
- **Cortes medidos:** 12 en Yacyretá, 12 en Itaipú, 6 en Iguazú y 9 en el Paraguay, todos en el archivo. Quedaron los que la página ya usaba. Yacyretá va de 79 a 100 en esta crecida según el corte; en las otras temporadas, de 86 a 98.
- **Iguazú:** no hay prueba de que baje. Con lo que trae hoy, en esta crecida trajo menos 4 de cada 10 veces. Es el 5 % del agua de Corrientes.
- **Si llueven más de 60 mm en Misiones en 7 días,** lo de Yacyretá se cumplió 90 de cada 100 en otras temporadas y 77 en esta (18 días); con menos, 97 y 100.
- **Paraguay:** con el río entre el 10 % más alto, en los 7 días siguientes Clorinda cambió entre −11 y +25 cm, Asunción entre −14 y +20 y Formosa entre −3 y +46, 8 de cada 10 veces (11, 10 y 6 temporadas). Bajó de verdad solo 1 a 4 de cada 10. En esta crecida, con el río así de alto, todavía no se pudo comprobar.

**La probabilidad total** (las dos cuentas dicen que baja; a 10 días):

| | Otras | Esta crecida | Siempre, con el río alto | Margen de la altura, otras / esta |
|---|---|---|---|---|
| Corrientes | 89 / 94 (168 días, 10 temporadas) | 86 (30 días, 2 veces) | 68 / 62 | −53 a +23 / −28 a +67 cm |
| Paso de la Patria | 90 / 93 (174, 10) | 87 (32) | 67 / 63 | −60 a +28 / −41 a +79 |
| Itatí | 88 / 91 (115, 7) | 93 (29) | 68 / 75 | −75 a +42 / −51 a +94 |

**Qué se dice en la página de ese corrimiento.** "Casi siempre quedó más alto" no se puede sostener: de −28 a +67 cm también hay días más bajos. Se dice el promedio a 10 días de `data/prueba_1998.json`: 23 cm más alto en Corrientes, 30 en Paso de la Patria y 36 en Itatí. A 7 días es de 6 a 15 cm.

- **Rehecho con otro programa:** Corrientes 90 / 94 / 86, Paso 90 / 94 / 88, Itatí 88 / 92 / 93.
- **Cuando falló en esta crecida** el Paraguay subía 20 cm o más por semana y Concepción todavía no bajaba: en esos días en Corrientes se cumplió 8 de 12. Con Concepción ya bajando, como hoy: 92 / 91 en otras temporadas (26 días, 7), y 3 de 3 en esta.
- **"Si llueve el doble, igual bajaría":** aun sabiendo la lluvia, en esta crecida la cuenta erró entre −31 y +41 cm en Corrientes. Una baja de 10 cm entra en ese margen: no se puede afirmar.

### Cuándo dejaría de subir: días desde el máximo de Concepción
Medido como se sabría ese día, no eligiendo el máximo con lo que pasó después. Un caso por crecida, desde 1982. "Dejó de subir" es el punto más alto antes de bajar 10 cm. La prueba se hace con las otras temporadas, sin las vecinas.

| | Casos (temporadas) | Días, 8 de cada 10 | El del medio | Cayó adentro: casos / temporadas | Con el máximo del 25/12 |
|---|---|---|---|---|---|
| Clorinda | 20 (12) | 9 a 23 | 11 | 80 / 85 | 3 al 17 de enero |
| Asunción | 20 (12) | 8 a 22 | 10 | 75 / 81 | 2 al 16 de enero |
| Formosa, con Alberdi hasta 2005 | 8 (6) | 13 a 21 | 16 | no alcanza para probarlo | 7 al 15 de enero |

- **Contra la cuenta de la página:** en esos días la cuenta erró la fecha por 10 días en promedio en Clorinda y Asunción; tomar el día del medio de las otras temporadas, 6,5. En Formosa la cuenta erró 1 día y esto 2. Hoy la cuenta dice 9/1 en Clorinda y Asunción y 12/1 en Formosa: queda adentro de los tres rangos.
- **Fallos:** marzo de 1985 (63 días, el río siguió creciendo por otra crecida), febrero de 2016 (4 días). En 4 de los 20 casos volvió a subir y superó ese punto antes de 45 días.
- **El Paraná alto no la atrasa:** con Corrientes en 6,50 m o más, en Clorinda dieron 9 a 19 días (8 casos).
- **Cortes vecinos:** 18 por ciudad, en el archivo. En Clorinda acertaron 67 a 89 % de los casos; con el río ya sobre la marca el rango es más corto (9 a 17), pero son 7 temporadas.
- **Límite:** Concepción llegó a 9,70 m. El caso más alto medido es 8,66. Con el río más desparramado puede tardar más: no hay con qué comprobarlo.

### Simulador con el pasado: probado, no entra
`scripts/medir_simulador.py`, `data/simulador.json`. El río de cada día con la lluvia que cayó desde esa fecha en los otros años. Días de río alto, sin ver esa temporada ni las vecinas. Cada rango prometía 80:

| A 10 días | El margen de hoy: cayó adentro / ancho | Solo la lluvia de otros años | Lluvia de otros años y error de la cuenta |
|---|---|---|---|
| Corrientes | 78 / 82 cm | 43 / 40 cm | 83 / 92 cm |
| Paso de la Patria | 79 / 104 | 39 / 48 | 83 / 114 |
| Itatí | 78 / 114 | 46 / 59 | 84 / 130 |
| Clorinda | 79 / 35 | 47 / 16 | 83 / 40 |

- **La chance de estar más bajo que hoy** no mejora en ningún plazo (7, 10, 14 y 30 días): da igual o un poco peor.
- **Por qué:** el margen de hoy sale de errores con lluvia desconocida, así que ya trae adentro la lluvia de otros años.
- **"En todos los veranos bajaría" no es 100 %.** A 10 días, cuando los otros años coincidieron todos, el río no bajó 7 de cada 100 días en Corrientes, Paso e Itatí, y 3 en Clorinda. A 30 días, entre 8 y 17.
- Formosa: menos de 8 temporadas, sin medir.

### Itatí baja 80 cm y Corrientes 10: ¿puede ser?
Sí. Desde 1981 hubo 20 días en que Itatí bajó más de 60 cm en 7 días y Corrientes menos de 25, en 14 temporadas: 1987 (90 y 7), 1995 (90 y 19), 2009 (93 y 9). Cuando la cuenta dijo que Itatí bajaría 50 cm más que Corrientes (92 días, 15 temporadas), dijo 61 y pasó 62. **Pero en esta crecida dijo 63 y pasó 27:** Itatí viene bajando menos de lo calculado.

### Bermejo y Pilcomayo: qué se sabe
`scripts/medir_bermejo.py`. **Sí hay altura al día** (estaciones automáticas del INA; se comparó con el puesto: 2 y 3 cm de diferencia). El caudal se publica con meses de atraso.

| | Hoy (29/12), deducido | Lo común en diciembre y enero | Parte del agua de Corrientes: lo común / en dic-ene / el máximo |
|---|---|---|---|
| Bermejo, El Colorado | 3,21 m, 42 cm menos que hace 7 días: unos 150 m³/s | 419 | 1,3 / 2,4 / 14 % |
| Pilcomayo, Misión La Paz | 3,17 m, igual que hace 7 días: unos 145 m³/s (119 a 257) | 238 | 0,5 / 1,4 / 25 % |

- Los dos traen hoy menos de lo común. Se espera más lluvia que lo normal ahí: puede cambiar.
- El Pilcomayo se mide muy lejos de su final y se desparrama en bañados: su parte es lo que pasa por Misión La Paz, no lo que llega. Cuánto llega al Paraguay no se sabe.
- El fondo de los dos ríos se mueve: la misma altura no da siempre el mismo caudal. Probada en años que no vio, la deducción erró en promedio 112 m³/s en el Bermejo y 68 en el Pilcomayo, contando también las crecidas.
- **Cómo se usa en la página** (`evidencia.deducido`): la altura del día (series 26506 y 37849) se busca en la tabla de altura y caudal, uniendo los dos renglones vecinos, y se redondea a 5 m³/s. Fuera de la tabla no se estira: se dice que no se sabe. "Poca" es menos que lo común del mes (diciembre y enero) o del año.
- **Nombres que engañan:** las series 35887 y 35888 del INA son caudales del Paraguay, en Puerto Bermejo y en Puerto Pilcomayo.

### Límite del caudal del Paraguay
La curva de Formosa llega hasta 10 m, lo más alto medido. Hoy tiene 10,55: el caudal sale de estirar la curva.

## La cuenta del pronóstico
Una por ciudad, en `scripts/lluvia.py`. Se ajusta con `scripts/calibrar_lluvia.py` y queda en `data/modelo_lluvia.json`.

**Qué estima.** Cuánto cambia la altura del puerto a 1, 2, 3, 5, 7, 10, 14, 16, 21 y 30 días. Entre esos días va una línea. También de 45 a 120, pero solo para estimar la fecha en que habrá bajado: no se muestra una altura.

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

### Por qué quedó corta en esta crecida
Vale hasta el 18/12. Desde el 19, en Clorinda, dice de más (ver "Control de los datos y las cuentas").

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
Sale de caminos simulados (sección siguiente). "Dijo" y "pasó" son porcentajes, a 7, 14, 21, 30, 45, 60, 75, 90 y 120 días, también en temporadas que la cuenta no vio.

| Ciudad | Qué | Dijo 1 a 3 de cada 10 | Dijo 4 a 6 | Dijo 7 a 9 | Días | Temporadas |
|---|---|---|---|---|---|---|
| Corrientes | Baja un metro | dijo 19, pasó 32 | dijo 52, pasó 62 | dijo 86, pasó 94 | 1290 | 27 |
| Corrientes | Baja de la marca | dijo 19, pasó 12 | dijo 51, pasó 36 | dijo 88, pasó 90 | 588 | 13 |
| Paso de la Patria | Baja un metro | dijo 20, pasó 29 | dijo 52, pasó 62 | dijo 86, pasó 93 | 1208 | 25 |
| Paso de la Patria | Baja de la marca | dijo 21, pasó 15 | dijo 52, pasó 46 | dijo 88, pasó 92 | 619 | 16 |
| Itatí | Baja un metro | dijo 22, pasó 25 | dijo 51, pasó 55 | dijo 87, pasó 94 | 863 | 21 |
| Itatí | Baja de la marca | dijo 22, pasó 30 | dijo 48, pasó 52 | dijo 89, pasó 95 | 441 | 14 |
| Clorinda | Baja un metro | dijo 19, pasó 30 | dijo 50, pasó 56 | dijo 81, pasó 85 | 3703 | 34 |
| Clorinda | Baja de la marca | dijo 20, pasó 22 | dijo 52, pasó 50 | dijo 82, pasó 81 | 2228 | 26 |

La separación más grande es la de Corrientes, bajar de la marca: dijo 51 y pasó 36, justo en el tope de 15 puntos. Ahí el río baja más tarde de lo que se dice. La cuenta anterior, medida en los mismos plazos, tenía el mismo defecto (56 y 38, contra 55 y 36). Se probó corregirlo con lo que pasó en las otras temporadas: acerca esos números, pero empeora el puntaje en 9 de los 10 casos. No se puso. En Formosa son 4 a 7 temporadas por grupo: no se muestra.

**"Casi no baja"** (menos de medio metro en 30 días). En general está bien medido, pero en los El Niño fuertes, en Corrientes, dijo 27 y pasó 46. La página lo avisa al lado.

### La fecha estimada y el puntaje de Brier (29/12/2026)
`scripts/medir_fechas.py` mide y escribe `data/fechas.json`; `scripts/fechas.py` simula en la página, en Python puro. Hasta esta fecha el repo **no usaba Brier**: había solo la tabla de "dijo" y "pasó".

**Cómo se simula.** Camino = altura de la cuenta + un error completo, de 0 a 120 días, que la cuenta cometió en un día de otra temporada. Se guardan hasta 8 días por temporada, repartidos, y cada temporada pesa igual. La chance de un día es la parte de los caminos que ya cruzó. La cuenta de altura se estiró a 75, 90 y 120 días solo para esto: de 1 a 60 días no cambió ni un número.

**Brier,** con el río sobre la marca o a menos de un metro. Promedio de los nueve plazos. 0 es perfecto; decir siempre 5 de cada 10 da 0,25. La cuenta anterior llegaba a 60 días: para comparar se la estiró a 120.

| Ciudad | Qué | Días | Temporadas | Frecuencia histórica | Cuenta anterior | **Ahora** | Mejora contra la anterior | Mejora contra la frecuencia |
|---|---|---|---|---|---|---|---|---|
| Corrientes | Baja un metro | 1290 | 27 | 0,119 | 0,086 | **0,084** | +2 % | +29 % |
| Corrientes | Baja de la marca | 588 | 13 | 0,137 | 0,089 | **0,086** | +4 % | +37 % |
| Paso de la Patria | Baja un metro | 1208 | 25 | 0,116 | 0,083 | **0,079** | +4 % | +32 % |
| Paso de la Patria | Baja de la marca | 619 | 16 | 0,129 | 0,074 | **0,072** | +2 % | +44 % |
| Itatí | Baja un metro | 863 | 21 | 0,117 | 0,073 | **0,070** | +3 % | +40 % |
| Itatí | Baja de la marca | 441 | 14 | 0,094 | 0,057 | **0,052** | +8 % | +45 % |
| Clorinda | Baja un metro | 3703 | 34 | 0,188 | 0,120 | **0,122** | −2 % | +35 % |
| Clorinda | Baja de la marca | 2228 | 26 | 0,228 | 0,120 | **0,099** | +18 % | +57 % |
| Formosa | Baja un metro | 527 | 7 | 0,168 | 0,414 | **0,110** | +73 % | +35 % |
| Formosa | Baja de la marca | 260 | 5 | 0,193 | 0,476 | **0,086** | +82 % | +55 % |

- **La mejora contra la cuenta anterior es chica** en el Paraná: 2 a 8 %. Sorteando las temporadas al azar, gana en 9 de cada 10 sorteos o más en todos los casos menos dos: bajar un metro en Corrientes (8 a 9 de cada 10) y en Clorinda, donde es un empate (2 % peor, dentro del ruido). Se usa igual en los dos objetivos porque con caminos distintos la marca podía salir antes que el metro.
- En Clorinda, bajar de la marca, la mejora es de 18 %. En Formosa la cuenta anterior no se podía calcular (pedía 5 temporadas): la comparación que vale ahí es contra la frecuencia histórica.
- Con el Paraguay alto, bajar un metro mejora 6 a 8 %, y bajar de la marca en Paso de la Patria empeora 1 %.
- Casi todo lo que se gana contra la frecuencia histórica es hasta el día 30 o 45. A 90 y 120 días, en el Paraná, da casi lo mismo.
- Con el río a más de un metro por debajo de la marca, bajar un metro empata con la cuenta anterior (entre 4 % peor y 2 % mejor).

**Las fechas,** donde se conocen los 120 días siguientes. Entre paréntesis, las temporadas:

| Ciudad | Qué | Error de la fecha, en días | Días de ancho del rango | El rango acertó: todos los años | Con el Paraguay alto | El Niño fuertes | En los El Niño fuertes, el error |
|---|---|---|---|---|---|---|---|
| Corrientes | Baja un metro | 10 | 38 | 82 % (26) | 77 % (13) | 62 % (3) | 33 |
| Corrientes | Baja de la marca | 11 | 13 | 74 % (12) | 69 % (8) | 54 % (3) | 34 |
| Paso de la Patria | Baja un metro | 10 | 32 | 85 % (23) | 78 % (11) | 61 % (3) | 32 |
| Paso de la Patria | Baja de la marca | 9 | 13 | 82 % (14) | 78 % (8) | 51 % (3) | 34 |
| Itatí | Baja un metro | 8 | 23 | 83 % (19) | 77 % (9) | 51 % (3) | 29 |
| Itatí | Baja de la marca | 6 | 10 | 82 % (12) | 74 % (6) | 55 % (3) | 16 |
| Clorinda | Baja un metro | 19 | 64 | 84 % (33) | — | 90 % (3) | 22 |
| Clorinda | Baja de la marca | 16 | 55 | 89 % (23) | — | 86 % (3) | 25 |
| Formosa | Baja un metro | 22 | 48 | 80 % (7) | — | 79 % (1) | 22 |
| Formosa | Baja de la marca | 12 | 25 | 77 % (5) | — | 95 % (1) | 6 |

- El error de la fecha era parecido leyendo la cuenta anterior en la mitad de la chance (Corrientes 11, Clorinda 17 a 20). Lo que cambia es que ahora la página la da, con su rango y cuánto se cumplió.
- **Límite serio:** los El Niño fuertes completos son 3 (1983, 1998 y 2016). En el Paraná el rango acertó entre 51 y 62 %, la fecha erró un mes en Corrientes y Paso de la Patria, y casi siempre porque el río bajó más tarde. Hoy vale ese número, y la página lo dice.
- Rango de 2 a 8 de cada 10: es la mitad de ancho, pero acierta 61 a 76 %, y 40 a 47 % en los El Niño fuertes del Paraná. Se dejó de 1 a 9, el mismo de las tarjetas y de la frase.
- **Coherencia con la curva:** usar el día en que la cruza la curva, cuando la cruza, erra lo mismo que la mitad de la chance (diferencias de un día o menos en promedio). También que la marca se corra lo mismo que el metro.

**Lo que se probó y no se puso** (Brier por 100, Corrientes; bajar un metro / bajar de la marca):

| Variante | Puntaje |
|---|---|
| Errores de la cuenta, todas las temporadas iguales (**la que quedó**) | 8,2 / 8,6 |
| Lluvia de cada año pasado, más el error que queda sabiendo la lluvia | 8,3 / 8,9 |
| Lo mismo, con más peso a los años de El Niño parecidos | 8,2 / 8,7 |
| Más peso a los días con la misma altura | 8,0 / 8,7 |
| Más peso a los años con El Niño parecido | 8,1 / 8,5 |
| Más peso a los días con el Paraguay igual de alto | 8,2 / 8,6 |
| Lo que cambió el río en otros años, sin la cuenta | 12,2 / 12,5 |
| Mitad simulación, mitad cuenta anterior | 8,2 / 8,7 |
| Mitad simulación, mitad frecuencia histórica | 9,0 / 9,8 |

Son empates o peores: quedó la más simple. Las variantes se eligieron mirando estos mismos años, así que la mejora real puede ser algo menor. Simular con la lluvia de otros años no agrega nada, porque los errores guardados ya traen la lluvia que no se esperaba.

### La frase de cada ciudad
`scripts/medir_frase.py` mide cuántas veces se cumplió "seguiría sobre la marca de evacuación por lo menos hasta tal día". El día es el anterior a que la chance de bajar llegue a 1 de cada 10. Entre paréntesis, las temporadas:

| Ciudad | Todos los años | Paraguay alto | El Niño fuertes | Esta crecida | Días probados |
|---|---|---|---|---|---|
| Corrientes | 96 % (8) | 94 % (5) | 93 % (4) | 100 % (1) | 301 |
| Paso de la Patria | 93 % (8) | 89 % (5) | 89 % (4) | 100 % (1) | 315 |
| Itatí | 81 % (9) | 65 % (5) | 58 % (4) | 100 % (1) | 153 |
| Clorinda | 96 % (19) | — | 96 % (3) | — | 1600 |
| Formosa | 97 % (4) | — | 96 % (1) | — | 174 |

- La tabla es con la chance simulada (29/12/2026). Con la cuenta anterior daba 91, 91, 65, 87 y 85 % en el peor grupo.
- En Corrientes la frase abarca 13 días en promedio, y 23 en Clorinda.
- **Itatí** no llega: en los El Niño fuertes se cumplió 58 %. Ahí va la altura a 7 días, que acertó 82 % en todos los años y 83 % en esta crecida.
- **Se probó avanzar más,** hasta una chance de 2 o 3 de cada 10. Se gana cerca de un día y se acierta menos: en Corrientes baja de 93 a 90 y a 84 %; en Paso de la Patria, de 89 a 71 y a 67 %. No se puso.
- **También se probó elegir ese tope** dentro del entrenamiento. Pidiendo 80 % al elegir, en temporadas no vistas quedaba entre 72 y 84 %. El valor fijo es más simple y acierta más.
- **"No llegaría a la marca",** con el río por debajo: en los El Niño fuertes no se cumplió lo suficiente. No se puso.

### ¿Se achicó el rango de fechas?
Medido antes de pasar a los caminos simulados.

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
| Lluvia que cayó | NASA POWER, modelo corregido con mediciones, desde 1981 | unos días; se completa con Open-Meteo |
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
| ONS, caudales de ríos | Iguazú, Tibagi, Chopim, Ivaí, Piquirí y otros, por día. Datos abiertos, 1 o 2 días de atraso | De a uno, no baja el error: igual o hasta 2,6 cm peor a 21 y 30 días. Sumados y solo de 5 a 14 días, sirve en Itatí |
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

### Itatí y los caudales de Brasil (29/12/2026)
De 5 a 14 días, la altura de Itatí es el promedio de dos cuentas: la de siempre y otra igual que además mira dos caudales, en miles de m³/s y con 2 días de atraso (la ONS publica lo de ayer a las 17 h):
- **q_arriba** = Porto Primavera + Rosana (Paranapanema).
- **q_medio** = Ivaí + Piquirí + Ivinhema + Amambai + Iguatemi.

Error medio en cm desde 2000, sin mirar la temporada ni las vecinas; cada temporada pesa igual. Antes → después:

| Con el río... | Días y temporadas | 5 días | 7 días | 10 días | 14 días |
|---|---|---|---|---|---|
| **Itatí**, a menos de 1 m de la marca o más alto | 272 y 9 | 19,5 → **16,2** | 29,3 → **25,0** | 43,6 → **38,0** | 56,1 → **52,7** |
| **Itatí**, sobre la marca | | 22,6 → **18,6** | 36,7 → **31,8** | 51,7 → **44,8** | 63,1 → **61,1** |
| Corrientes, a menos de 1 m o más alto | 381 y 12 | 10,7 → 10,7 | 17,7 → 16,3 | 29,2 → 26,6 | 41,2 → 40,1 |
| Corrientes, sobre la marca | | 9,8 → 11,4 | 14,6 → 14,6 | 24,8 → 25,9 | 46,4 → 46,8 |
| Paso de la Patria, a menos de 1 m o más alto | 393 | 13,5 → 13,0 | 22,7 → 21,1 | 37,7 → 35,2 | 49,7 → 49,3 |
| Paso de la Patria, sobre la marca | | 10,8 → 10,9 | 18,1 → 18,1 | 27,8 → 28,3 | 43,4 → 42,1 |

- **Entra solo en Itatí.** En las otras dos no gana cuando el río está sobre la marca, que es cuando importa. En Itatí gana en 8 de 9 temporadas. En esta crecida: 35 → 32 cm a 7 días y 73 → 69 a 14.
- **Contando también los años sin caudales** (desde 1981, 868 días), que es lo que muestra `comparar_cuentas.py`: 26,2 → 24,4 a 7 días y 56,7 → 55,4 a 14.
- **No es casualidad del método:** con los caudales de dos años antes no gana (29,3 → 29,9 a 7 días). Con un día más de atraso gana algo menos (26,0).
- **La mejora se sostiene eligiendo a ciegas.** Para cada temporada se eligió la forma (qué caudales, cuenta entera o mitad y mitad, o no usarlos) mirando solo las otras. Itatí a 5, 7, 10 y 14 días: 19,5 / 29,3 / 43,6 / 56,1 → 15,8 / 22,0 / 34,3 / 54,0; sobre la marca, 22,6 / 36,7 / 51,7 / 63,1 → 20,2 / 27,5 / 38,7 / 60,2. A 7 días gana en 8 de 9 temporadas. En ninguna se eligió dejar los caudales afuera. A 14 días la ganancia es chica: gana en 4 de 9.
- **La misma prueba en las otras dos:** Corrientes sobre la marca no gana (14,6 → 14,7 a 7 días y 24,8 → 25,9 a 10). Paso de la Patria gana poco (18,1 → 16,8 a 7 días, 27,8 → 27,6 a 10): queda para revisar.
- **Con cuidado:** a ciegas casi siempre salía elegida la cuenta entera, con Itaipú y el Iguazú además de los ríos de arriba. Quedó la de mitad y mitad, que gana menos a 7 días pero se aparta menos de la cuenta de siempre. Son 9 temporadas. La historia de la ONS puede tener correcciones que el dato del día no tiene.
- **Desde el día 16 no se usan:** a 30 días empeoraba entre 8 y 18 cm, porque desde 2000 hay menos crecidas para aprender.
- **Si falta alguno de los siete caudales,** queda la cuenta de siempre y la página lo avisa.
- **Posadas:** no cambia nada (9,2 → 9,1 cm a 7 días). El lago manda.

### Problemas encontrados en los datos
- Corrientes tiene 37 días sin lectura desde 1981 (26 en enero de 2010); Clorinda, 319; Formosa, 99 desde 2006. Los huecos largos no se completan.
- Había saltos de 1 m de un solo día en Clorinda (2002, 2006, 2008) y Formosa (2008, 2009, 2012): errores de carga, ya borrados.
- La lluvia de la NASA en Paraguay, comparada con ERA5, sube desde 2001 por cambios de satélite. No se corrigió: ninguna de las dos es la verdad.
- Los 236 mm del 19/12/2026 en el centro de Paraguay son un error de lugar y de cantidad: los pluviómetros de la DMH dan unos 70 mm entre el 18 y el 19 ahí, y 106 el 19 más al norte, donde la NASA puso 4. Sumada toda la cuenca, coinciden (ver "Control de la lluvia").

### Cuándo rehacerla
Una vez por año, después de la crecida (julio), o si cambia una fuente: `bajar_historia.py`, `bajar_alturas.py`, `calibrar_lluvia.py`, `medir_certeza.py`, `medir_fechas.py`, `medir_frase.py`, y las pruebas. No lo hace el programa solo: un dato malo podría torcer la cuenta sin que nadie lo vea.

## La lluvia prevista
- La de Open-Meteo llega al día 16 en los 14 afluentes.
- **Ayuda.** Con pronósticos guardados de 2000 a 2019 (`scripts/aprendizaje_prevista.py`; GEFS, el modelo de la NOAA; 519 días altos y 10 temporadas en Corrientes), usarla baja el error de 15,7 a 14,3 cm a 7 días, de 30,8 a 25,7 a 10 y de 44,0 a 33,0 a 14. En Clorinda, de 13,4 a 12,2 a 7 días y de 20,1 a 18,3 a 10. Con Corrientes sobre 7 m no mejora.
- **Hasta dónde acierta.** La correlación con lo que llovió es de 0,55 a 0,8 en la primera semana, de 0,1 a 0,45 entre los días 8 y 11, y casi nula desde el 12.
- Acercarla a lo típico a medida que pasan los días no bajó el error. Se deja como viene.
- **Dato dudoso.** El 19/12/2026, en el centro de Paraguay, la NASA marca 236 mm y Open-Meteo 29. Cambiar uno por otro mueve Corrientes 2 cm o menos, Clorinda 4 o menos y Formosa 8 a 30 días. Se deja el de siempre y se avisa.
- La lluvia de la NASA en el alto Pilcomayo cae de 1.850 a 650 mm por año desde fines de 1997, por un cambio de satélite. No se comparan esos años con los de ahora.

## El Alto Paraná
`scripts/medir_alto_parana.py` mide todo esto con la ONS desde 2000 y lo guarda en `data/alto_parana.json`. `scripts/alto_parana.py` lo usa cada día.

### Las fuentes
| Dato | Control | Resultado |
|---|---|---|
| Itaipú (ONS) | Lo que sale = turbinas + vertido todos los días; sin huecos en 27 años. Itaipú informó unos seis días con más de 30.000 m³/s entrando en diciembre | Confiable |
| Rosana, Salto Caxias, Piquirí (ONS) | Contra la telemetría por hora de la ANA, 28 días de diciembre: difieren 0,3 %, 0,8 % y 0,1 %. Corriendo un día la comparación, entre 8 y 21 %: las fechas están bien | Confiable. Es la misma medición por otro camino, no otra medición |
| Porto Primavera (ONS) | Con Rosana, contra Porto São José, estación de río más abajo: 1.093 días, 5,5 % de diferencia y 3,5 % de más | Confiable |
| Salto Caxias por todo el Iguazú | Contra las Cataratas, 28 días: 26 % | Con reparos: entre medio entra agua y pasa tiempo |
| São Simão, Água Vermelha | El número está bien, pero con Três Irmãos son 42 % de lo que entra a Itaipú, y 34 % con más de 18.000 | Con reparos: no explican una crecida |
| Três Irmãos por el Tietê | Comparte agua por un canal con Ilha Solteira. El 27/12/2026: 952 m³/s, contra 2.987 en Nova Avanhandava. "Más" o "menos agua" a 7 días da distinto 61 % de los días | No servía: desde el 29/12/2026 se usa Nova Avanhandava |

La ONS publica cada día hacia las 17 h lo del día anterior. "Defluente" es lo que sale y es la que se usa; "natural" es un cálculo de lo que pasaría sin represas y no sirve acá.

### De dónde viene lo que entra a Itaipú
| | Todos los días | 15.000 a 20.000 m³/s | Más de 20.000 | Diciembre de 2026 |
|---|---|---|---|---|
| Porto Primavera | 62 % | 50 % | 58 % | 38 % |
| Paranapanema (Rosana) | 13 % | 15 % | 16 % | 18 % |
| Ivaí | 7 % | 10 % | 10 % | 12 % |
| Piquirí | 5 % | 8 % | 6 % | 8 % |
| Ivinhema, Amambai e Iguatemi | 6 % | 7 % | 7 % | 12 % |
| Sin medir | 7 % | 10 % | 5 % | 12 % |
| **Error de la suma, m³/s** | 375 (3,5 %) | 790 (4,6 %) | 1.103 (4,9 %) | 807 (3,6 %) |

Porto Primavera ya trae el Paranaíba, el Grande y el Tietê: no se suman otra vez. Lo que no se mide se calcula con el Ivaí, el Piquirí y los del sur. El margen que se muestra es 5,3 % con el río bajo y 7 % con más de 14.000 m³/s, y acierta 8 de cada 10 veces en temporadas no vistas. Lo que entra a Itaipú y lo que sale difieren 883 m³/s por día; en diciembre de 2026, 1.260: es agua que guarda o suelta.

**Viaje hasta Itaipú, en días** (entre paréntesis, con el río alto): Porto Primavera y Rosana 2, de 1 a 4 (2, con cola de 5 a 8, porque el valle se inunda); Ivaí 1, de 1 a 3 (0 a 5); Piquirí 0 a 1 (0 a 2); los del sur 0 a 5.

### Las represas
Lugar libre el 28/12/2026, en hm³: Paranaíba 20.903, Grande 6.404, Paranapanema 3.088, Ilha Solteira 2.670, Tietê 2.097, Itaipú 1.053, Iguazú 784, Porto Primavera 404. Guardar 1.000 hm³ en un día saca 11.574 m³/s: Itaipú y Porto Primavera juntas llenan todo su lugar en unas 16 horas del caudal de ese día. **No pueden frenar una crecida así.** Lo grande está al norte, donde esta vez no se juntó el agua. Mirar cuánto están llenas no adelanta mejor a Itaipú (a 5 días, 1.385 contra 1.356 m³/s de error).

### Itaipú unos días antes
Error medio de lo que soltaría, en m³/s, en temporadas no vistas: suponer que sigue igual / mirar solo Itaipú / mirar los ríos:

| Itaipú suelta hoy | 3 días | 5 días | 7 días | 10 días |
|---|---|---|---|---|
| Más de 12.000 (1.905 días) | 1.393 / 1.272 / **1.071** | 1.807 / 1.639 / **1.486** | 2.118 / 1.966 / **1.806** | 2.560 / 2.336 / **2.271** |
| Más de 18.000 (341 días) | 1.573 / 1.459 / **1.252** | 2.299 / 2.169 / **1.836** | 2.957 / 2.811 / **2.484** | 3.750 / 3.490 / **3.326** |

Se muestra a 7 días, con margen de 21,5 % con el río alto. A 14 días ya casi no agrega. **No ve venir la lluvia que no cayó:** el 15/12/2026 daba 22.400 m³/s para el 22, y fueron 31.051.

### Lo que falta y lo dudoso
Mismas funciones que la contraprueba. Itaipú escondida se deduce con Puerto Iguazú y los ríos de arriba con 709 m³/s de error (3,4 %) cuando pasan más de 18.000; solo con Puerto Iguazú, 1.139. Falsas alarmas: 0,7 % de los días en Itaipú y en Porto Primavera. Ve un dato 30 % más bajo en 86 y 76 de cada 100 casos, y uno 15 % más bajo casi nunca. Del Ivaí, el Piquirí y el Paranapanema solo se avisa si falta el dato o es imposible.

**No se pudo leer:** el boletín hidrológico de Itaipú (itaipudigital.sharepoint.com, bloqueado); hidrologia.itaipu.gov.br y jie.itaipu.gov.br no responden; www.simepar.br no permite lecturas automáticas.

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
- En nueve estaciones con datos viejos (NOAA GHCN, 1991-2020) la NASA parecía marcar de menos, pero en semanas y meses completos ese faltante no aparece (ver "Calidad de los datos"). Se retiró la comparación de esta temporada con lo normal que se había hecho con esa corrección.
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

**Open-Meteo, el que usa la cuenta de la altura, no se pudo medir:** el 29/12 agotó el cupo diario (429). Publica sus pronósticos anteriores (`previous-runs-api.open-meteo.com`), así que se puede medir otro día, sin pasarse del cupo. Se midieron los modelos que él mismo junta. Desde ahora se guarda una foto por día.

**Revisado por segunda vez** con otro programa: 5,94 el promedio, 6,53 la NOAA y 6,97 el europeo a 3 días (7.196 casos); 9,46, 10,18 y 10,88 de 4 a 7. La ventaja del promedio a 3 días es de 0,4 a 0,8 mm sobre la NOAA y de 0,9 a 1,2 sobre el europeo (90 de cada 100 sorteos por mes). Seis pronósticos viejos bajados de nuevo y leídos con la librería oficial dieron idéntico. **Por eso la página muestra el promedio** (29/12 en Corrientes: 39 mm; antes 70).

**Lo que dan los servicios no es un margen.** Parte de las veces en que lo que cayó quedó entre la NOAA y el europeo, a 3 días:

| Caso | Quedó adentro | Cayó menos que los dos | Cayó más que los dos |
|---|---|---|---|
| Todos los días (7.196) | 55 % | 28 % | 17 % |
| Se esperaban 15 mm o más (2.108) | 34 % | 53 % | 14 % |
| Los dos se llevan 30 mm o más (286) | 66 % | 25 % | 9 % |

Cuando el promedio espera 15 mm o más, en la zona caen en promedio 7 menos según la NASA.

### ¿Con qué servicio erra menos la altura?
`scripts/medir_servicio_altura.py`. Mismos días para todos, la cuenta sin esa temporada ni las vecinas, del modelo europeo solo hay desde marzo de 2024. Error en cm con el río a un metro de la marca o más alto. **Es una sola temporada, esta:** no alcanza para cambiar nada. "Respaldo" es el promedio 7 días y después lo típico.

| | Lluvia típica | NOAA | Europeo | Promedio | Respaldo | Sabiendo la lluvia |
|---|---|---|---|---|---|---|
| Corrientes, 7 días (28) | 24,7 | 21,0 | 18,8 | 19,8 | 19,8 | 20,4 |
| Corrientes, 14 días (24) | 60,2 | 28,8 | 31,3 | 28,9 | 31,8 | 38,2 |
| Corrientes, 16 días (23) | 68,5 | 31,2 | 36,6 | 33,3 | 40,3 | 38,8 |
| Itatí, 7 días (22) | 39,0 | 30,2 | 28,5 | 29,2 | 29,2 | 32,1 |
| Itatí, 16 días (19) | 79,7 | 50,5 | 51,9 | 49,9 | 59,4 | 42,5 |
| Clorinda, 7 días (8) | 29,8 | 23,1 | 19,5 | 20,0 | 20,0 | 20,5 |

- Con tres temporadas y también río bajo, a 7 días: Corrientes 43,2, 43,6 y 43,3; Clorinda 9,7, 9,8 y 9,5. Empate.
- **No se cambia el servicio de la cuenta,** así que certeza, fechas y frase no hay que medirlas de nuevo por esto. Open-Meteo no se pudo probar directamente.
- **El respaldo sirve:** a 7 días erra igual que los otros; a 16, entre 7 y 10 cm más en el Paraná con río alto, y mucho menos que sin pronóstico.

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
Los días que usa la página son los de "Tiempos de viaje", "Desde que llueve": un solo lugar. Otra medición, contando desde que llegó una décima parte de la suba hasta nueve, dio parecido en el Paraná (Iguazú a Corrientes, 5 a 9 días; Misiones, 1 a 7) y en Clorinda (1 a 13) y Formosa (3 a 15). Difiere en el final de la lluvia del Paraguay hasta Corrientes: 9 días contra 14 o 15.

### Las cuentas que usan lluvia, rehechas aparte
Con los datos del 29/12 y otro programa: lluvia de la temporada y de 7 días de los seis grupos, normales, puestos, lluvia de los 14 afluentes, humedad previa, m³/s por lluvia, y altura de Corrientes y Clorinda a 3, 7, 14, 16 y 30 días. **Todo dio igual** (a 30 días hasta 5 cm de diferencia, que es el suavizado de la curva). Se encontró y corrigió:
- la zona "Río Paraguay" de Formosa, Clorinda y Asunción tenía un punto en el Tebicuary y otro al lado de Formosa: ahora hay una zona propia, `paraguay_norte`;
- los tiempos de llegada, que eran supuestos;
- un día sin dato contaba como 0 mm en la lluvia de 3 y 5 días y en las sumas de la temporada.

Si no cayera una gota en 16 días, a 30 días Corrientes estaría 105 cm más abajo que con la prevista. Usar la NOAA en vez de Open-Meteo los primeros 7 días la baja 12 cm; usar MET Noruega la sube 4.

### Las fuentes, una por una
| Fuente | Qué da | ¿Confiable? |
|---|---|---|
| Open-Meteo, prevista | mm por punto, 16 días. La que usa la cuenta de la altura | **Con reparos:** sin medir. El 29/12 daba 70 mm a 3 días en Corrientes; MET Noruega 63, SMN 26 y NOAA 15. Limita los pedidos |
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
- **Pendientes, sin probar:** SENAMHI de Bolivia (cabeceras del Pilcomayo y el Bermejo; servirían Tarija, Villamontes y Bermejo, no Santa Cruz de la Sierra, que es de otra cuenca) y CEMTEC de Mato Grosso do Sul (Alto Paraguay). La red donde se trabaja no los permite.
- **MERGE y las estaciones IAT e INMET (por la ANA) dentro de la cuenta:** no se probó si bajan el error. Hoy sirven solo para controlar.
- **`ws.smn.gob.ar`** contestó 503 y **`www.smn.gob.ar`** 403.

## Las dos cuentas: ¿va a bajar?
`python scripts/medir_acuerdo.py` (menos de un minuto) toma los días con el río a menos de un metro de la marca o más alto en que la cuenta de la altura decía que en 10 días bajaba 5 cm o más. Los separa según si el agua ya salida de Itaipú y el Iguazú también decía menos. Sin mirar la temporada ni las vecinas; caudales desde 2000, con su día de atraso.

| Ciudad | Las dos dicen que baja | Solo la cuenta de la altura | Esta crecida, las dos |
|---|---|---|---|
| Corrientes | bajó 89 % (168 días, 10 temporadas) | 43 % | 86 % (30 días) |
| Paso de la Patria | 90 % (174, 10) | 41 % | 87 % (32) |
| Itatí | 88 % (115, 7) | 51 % | 93 % (29) |

La cuenta de caudales sola no sirve para decir cuánto: a 7 días, con el río a 6 m o más, erró 27 cm contra 17 de la cuenta de la altura. Promediarlas tampoco mejora (19). Por eso se usa solo para confirmar si baja.

## Las causas de lluvia: "no llovería más de X mm"
`python scripts/medir_razones_lluvia.py` (sin red) escribe `data/razones_lluvia.json`. Previsto: promedio de la NOAA y el modelo europeo, 7 días desde mañana, según la superficie de cada afluente. X se ajusta con las otras temporadas y se cuenta en la que quedó afuera, redondeado para arriba de 5 en 5.

Se probaron cuatro formas: recta libre, los 60 días más parecidos, previsto más un número fijo, y recta que nunca da menos que lo previsto. Quedó la última: la libre erra algo menos en el Alto Paraná, pero diría "no más de 40" con 42 anunciados. Los cortes de 15 y 50 mm son los que ya usaba la página.

Cuántas veces se cumplió, sobre 100. Cada número es el más bajo entre dos lluvias registradas (NASA y MERGE), octubre a marzo y temporadas parejas. 472 días y 4 temporadas; esta crecida, 40 días:

| | X para 90 | Otras | Esta crecida | X para 80 | Otras | Esta crecida |
|---|---|---|---|---|---|---|
| Alto Paraná | previsto + 4 mm | 90 | 95 | previsto + 1 | 86 | 95 |
| Iguazú y Misiones | previsto + 15 | 88 | 92 | previsto + 9 | 81 | 87 |
| Paraguay río arriba | previsto x 1,15 + 12 | 90 | 82 | previsto x 1,10 + 5 | 83 | 80 |

- **Con 50 mm o más previstos:** 98, 86 y 90; en esta crecida, 100, 92 y **73** (Paraguay, 23 días). En el Paraguay hay que mostrar 73, no 90.
- **Solo la NOAA, 7 temporadas:** para 90, entre 90 y 92; para 80, entre 83 y 85. En esta crecida, el X para 80 del Paraguay se cumplió 65.
- **Días seguidos no son casos sueltos:** hay un pronóstico cada dos días y cada uno mira siete. 40 días son unas 11 semanas distintas.

**Más lluvia que lo normal en el Iguazú y Misiones (va en contra).** Cuando se previó 1,15 veces lo normal o más, llovió más que lo normal 77 % de las veces en todo el año, 64 % de octubre a marzo (59 días, 3 temporadas) y 86 % en esta crecida. Sin mirar el pronóstico, de octubre a marzo pasa 27 %; en esta crecida, 67 %. En el Paraguay río arriba: 65 % de octubre a marzo contra NASA y 56 % contra MERGE; en esta crecida, 78 %.

**¿Sirve la lluvia registrada?** NASA contra MERGE, de 2021 a 2026: igual en el Alto Paraná (1,00) y el Iguazú con Misiones (1,02); en el Paraguay río arriba la NASA marca 18 % más, y en el alto Pilcomayo y el Bermejo, 26 % más. Cambiar una por otra mueve "poca" y "doble" 7 puntos o menos.

- **Lo que se anuncia para el Alto Paraná viene pasado:** desde 2024 el promedio previó 1,46 veces lo que registró la NASA y 1,40 lo que registró MERGE. No se corrigió: la cuenta de la altura usa Open-Meteo, que no se midió.
- **De dónde sale NASA POWER:** el propio servicio dice MERRA-2, y GEOS-IT en los últimos meses. Es un modelo corregido con mediciones, no una foto de satélite. Su día es el del sol del lugar (empieza cerca de la 1 de la mañana de Argentina); el del pronóstico guardado empieza a las 21. En una semana casi no importa.
- `data/evidencia.json` y `data/prob_lluvia.json` se rehicieron con otro programa: iguales. **Con reparos:** "50 mm en 3 días" en octubre a marzo dijo 77 % y pasó 61 % (84 casos): algo más que los 15 puntos permitidos.

## ¿Por qué bajaría? Las pruebas
`python scripts/medir_evidencia.py` (menos de un minuto, sin red) escribe `data/evidencia.json`.

**La lluvia prevista a 7 días en el Alto Paraná** (Paranaíba, Grande, Tietê, Paranapanema, Ivaí y Piquirí, según su superficie), contra la NASA. Son pronósticos hechos en su momento, sin nada que ajustar:

| | NOAA, 7 temporadas | Promedio con el europeo, 4 temporadas | Se muestra |
|---|---|---|---|
| Se previó poca (0,85 veces lo normal o menos) y llovió menos que lo normal | 90 % (553 días); octubre a marzo, 95 % | 95 %; 96 % | 8 de cada 10 |
| Sin mirar el pronóstico, llovió menos que lo normal | 70 % | 71 % | no |
| Se previeron 15 mm o más y no llovió más del doble | 98 % (584 días); 99 % | 99 %; 99 % | 9 de cada 10 |

Con cada temporada pesando igual, el más bajo es 89 %. La cuenta de la altura usa Open-Meteo, que todavía no se pudo medir.

**Itaipú a 7 días.** Con más de 18.000 m³/s, cuando los ríos de Brasil decían 10 % menos o más, soltó menos en 86 % de 108 días (12 temporadas) y en 80 % de los 21 de esta crecida. Con 12.000 o más, en esta crecida fue 64 %: ahí no se dice.

**Cuánto depende de la lluvia que falta caer.** Con los datos del 29/12/2026, el cambio al 8/1, en cm:

| | Sin una gota más | Con la prevista | Con el doble |
|---|---|---|---|
| Corrientes | −62 | −33 | −12 |
| Paso de la Patria | −81 | −48 | −20 |
| Itatí | −172 | −127 | −83 |

- **Corregido:** la frase del doble de lluvia multiplicaba solo los primeros 7 días y hablaba del día 10. Decía 14 cm en Corrientes y eran 21; en Itatí, 27 y eran 44.
- **Es frágil:** con los datos del día anterior, si llovía el doble Corrientes no bajaba. Por eso la frase cambia sola.
- **Lo ya medido alcanza hasta el 5/1** en Corrientes: el agua que salió de Itaipú hasta el 28/12 tarda de 4 a 8 días. El 8/1 depende de lo que salga del 31/12 al 4/1, que se estima con los ríos de Brasil.

**Formosa, Clorinda y Asunción (29/12/2026).** En la cuenta rehecha a 7 días, Clorinda dijo entre 53 y 67 cm de más los últimos tres días, y Formosa entre 14 y 31. Se miró qué pasó otras veces que Concepción ya bajaba 10 cm y Clorinda, a 6 m o más, seguía subiendo (114 días, 12 temporadas): en 7 días subió hasta 23 cm más en 9 de cada 10 días. La curva daba 41. Formosa a 7,3 m o más (82 días, 5 temporadas): hasta 40 cm, y nunca más de 64. La curva daba 82. **No se puso como límite en la página:** depende de lo rápido que viene subiendo, en 2019 Clorinda subió 83 cm, y quedarse corto es peor que pasarse. Sirve para saber que la curva no es confiable ahí.

**El punto más alto.** `python scripts/medir_tope.py` (20 segundos). El tope de antes se cumplía 80 % en todos los años, pero 70, 76 y 66 % con el Paraguay alto, como ahora (Corrientes, Paso de la Patria, Itatí). Se agrandó hasta llegar a 80 % también ahí, con el río arriba de la marca:

| | Se suma | Otros años | Con el Paraguay alto | Esta crecida |
|---|---|---|---|---|
| Corrientes | 10 cm (antes 3) | 84 %, 12 temporadas | 80 %, 8 temporadas | no lo pasó en 30 días |
| Paso de la Patria | 16 cm (antes 4) | 87 %, 14 | 80 %, 8 | lo pasó 1 de 37 |
| Itatí | 101 cm: no se muestra | 92 %, 12 | 84 %, solo 6 | no lo pasó en 28 |

Con el río a menos de un metro por debajo de la marca, en esta crecida se pasó 11 de 32 días en Corrientes y 14 de 26 en Paso de la Patria: ahí no hay tope. En Clorinda lo pasó 4 de 19. Formosa tiene 7 temporadas y en esta crecida todavía no se cumplieron los 30 días. En la prueba no se usa la lluvia que cayó después: se supone la normal de la época. La página usa la prevista, así que no es exactamente la misma cuenta.

**El Iguazú, en Andresito o en Salto Caxias.** Del 21 al 28/12 bajó 73 % en Andresito y 11 % en Salto Caxias. No se contradicen: Salto Caxias queda río arriba y había bajado 65 % del 20 al 27, hasta que el 28 pasó de 1.448 a 2.693 m³/s. Esa agua todavía no estaba en Andresito.

**El pronóstico del INA del 22/12** se sacó de lo que la página bajó el 29/12 a la mañana y quedó en el historial del repositorio.

## Lo que se probó y no se puso
`python scripts/comparar_cuentas.py` repite las que se pueden cambiar con un parámetro (menos de un minuto). Las demás se probaron una vez, al hacer la cuenta.

| Qué | Resultado |
|---|---|
| Caudales de Itaipú, el Iguazú y Yacyretá en la cuenta | No baja el error cuando ya están los puertos vecinos |
| Caudales de los ríos que van a Itaipú, en Corrientes y Paso de la Patria | Con el río sobre la marca no baja el error. En Itatí sí: ver "Itatí y los caudales de Brasil" |
| Lluvia de cada afluente por separado | No baja el error contra la lluvia por grupos |
| Afluente por afluente en m³/s, con embalses y retardo | No baja el error |
| Estimar el caudal y pasarlo a altura | No baja el error |
| Suelo mojado, lluvia al cuadrado, subida por lluvia | No bajan el error |
| Corregir con lo que se erró estos días | Empeora en el Paraná; en Clorinda, de 13,9 a 13,6 a 7 días: casi nada |
| Tope de 3 desvíos también a la subida del río | Empate en otros años; peor en esta crecida en Clorinda y Formosa |
| Lluvia de los afluentes del Paraguay en Itatí | Empeora: ese río desemboca más abajo |
| Porto Murtinho y Ladário, río arriba de Concepción (historia 1981-2026: ANA de Brasil y DMH) | Clorinda: igual hasta 14 días, de 44,6 a 41,5 cm a 30, y algo peor en esta crecida desde el día 10. Formosa: igual a 7 días, de 11,6 a 10,7 a 14 y de 49,7 a 43,3 a 30, pero con solo 8 temporadas y eligiendo la mejor de 7 variantes. No corrige lo que la cuenta se pasa en esta crecida: no se puso |
| Seguir la ola desde el máximo de Concepción (solo días en que ya baja) | Peor en los seis plazos, de 3 a 30 días. Clorinda a 7 días: 8,6 cm contra 6,9. Mitad y mitad con la cuenta de hoy: 7,3, tampoco mejora |
| Tebicuary en Clorinda y Formosa | Empate. Desemboca unos 45 km más abajo de Formosa: no se pone |
| Historia de crecidas parecidas, desde el pico | No baja el error |
| Días del pasado parecidos a hoy | No baja el error |
| Entrenar con todos los días, o con lluvia de ERA5 | No baja el error |

## Calidad de los datos (30/12/2026)
Lo mide `scripts/medir_calidad.py` y queda en `data/calidad_datos.json`. **No hay un "% de confiabilidad" general:** cada fuente tiene su error, en cm o en %.

| Fuente | Contra qué | Difiere en promedio | 8 de cada 10 días |
|---|---|---|---|
| Altura en Corrientes | estación automática al lado, esta crecida | 2,1 cm | 2 cm |
| Clorinda | ídem | 3,6 cm | 5 cm |
| Formosa | ídem | 7,8 cm | 12 cm |
| Itatí | ídem | 8,1 cm | 11 cm |
| Asunción, Paso de la Patria, Rosario, Concepción, Itá Ibaté | puertos vecinos (techo: el error es menor) | 2,7 · 3,6 · 4,6 · 5,0 · 9,8 cm | 4 a 14 cm |
| Puerto Iguazú | nada | no se pudo medir | |
| Yacyretá, lo que suelta | caudal de Itatí 2 días después, más de 20.000 m³/s (techo) | 8,8 % | 14 % |
| Itaipú, lo que suelta | altura de Puerto Iguazú (techo) | | 8 % |
| Iguazú en Andresito | Cataratas, año 2026 | 15 % | 23 % |
| Lluvia NASA | 8 pluviómetros de Paraguay, 30 días | 22 % | 35 % |

- **La estación automática sirve de testigo solo desde 2025.** Antes se descalibró: en Clorinda 1,5 m en 2020, en Itatí 2,5 m en 2022.
- **Encarnación no es testigo:** es idéntica a Posadas en 25 de 30 días, parece la misma lectura publicada dos veces.
- **La NASA no queda siempre corta.** Los pluviómetros de NOAA informan cerca de la mitad de los días, y más los de lluvia (en los días sin informe la NASA marca menos de la mitad). Día por día parecía 10 a 25 % corta; en meses completos va de 15 % de menos a 27 % de más según la estación, y el promedio da 0. Lo que este documento decía con esa corrección se retiró.

### Errores encontrados en las series guardadas
Están en `data/correcciones_datos.json`, con su prueba. **Los archivos originales no se tocaron.**
- **Fechas corridas un día** en todas las series del INA durante siete horarios de verano (1988 a 1993, 2007 a 2009; unos 860 días). Se guardaron con la hora de hoy. `fuentes.py` ya usa la hora que regía: la próxima descarga completa sale bien. Hoy no cambia nada. Corregirlo mueve el error del pronóstico 0,2 cm o menos.
- **Rosario (Paraguay):** un metro de menos de 1990 a 1995 (salta 1,01 m el 1/1/1996), un metro de más de fines de 2000 a 2002, y tres tramos dudosos entre 2011 y 2013. Sacarlos baja el error de Clorinda a 7 días de 7,5 a 7,3 cm, pero gana en 16 de 28 temporadas: no alcanza para cambiar la cuenta.
- **Clorinda y Asunción** se separan 40 a 85 cm en 1990. No se sabe cuál está mal.
- **Puerto Iguazú, 10/6/2014:** se había borrado 38,6 m por el límite de salto, y era una crecida verdadera.

### Correcciones guardadas y qué cambiarían (30/12/2026)
`data/correcciones_datos.json`: 64 anotadas, 61 aprobadas. Las de fecha son una por serie y verano (53). Las otras 8 aprobadas: cinco tramos de Rosario, Itá Ibaté 1995, Clorinda 2026 y Puerto Iguazú 10/6/2014. Dudosas: Clorinda 7 al 29/1/2026, Clorinda noviembre de 2015 y Rosario noviembre de 1985.
- **Resuelto: en 2026 estaba mal Clorinda, no Asunción.** Del 30/1 al 15/4 es la altura de Asunción más un número fijo (1,12 y después 1,22 m): copiada, no leída. El 16/4 baja 47 cm mientras Asunción sube 24 y Formosa 27.
- **Resuelto: en 1995 estaba mal Itá Ibaté, no Itatí.** Itatí coincide con Paso de la Patria y Corrientes.
- La segunda serie de Clorinda (Red Hidrológica, 6524) no sirve de testigo: en 2026 también repite Asunción más 0,58 o 0,61 m.
- **Si la cuenta aprendiera con el pasado corregido** (error en cm, temporadas no vistas):

| Ciudad | 7 días: hoy → corregido | Temporadas que gana | 14 días: hoy → corregido | Temporadas que gana |
|---|---|---|---|---|
| Corrientes | 16,4 → 16,4 | 9 de 16 | 40,3 → 40,5 | 10 de 24 |
| Paso de la Patria | 20,9 → 20,9 | 13 de 21 | 48,1 → 48,4 | 10 de 22 |
| Itatí | 23,7 → 23,7 | 8 de 16 | 54,0 → 54,5 | 5 de 18 |
| Clorinda | 7,5 → 7,3 | 15 de 25 | 16,6 → 16,2 | 13 de 28 |
| Formosa | 5,7 → 5,8 | 1 de 5 | 11,6 → 11,7 | 3 de 7 |

No llega a 2 de cada 3 temporadas en ninguna: **la cuenta no se cambia**.

### Alturas viejas encontradas (30/12/2026)
| Lugar y fecha | Altura | Estado |
|---|---|---|
| Formosa, 1 al 6/6/1983 | 10,73 m (el INA daría 10,78 el 3/6) | visto en el buscador, sin abrir la fuente |
| Formosa, 12 al 14/6/1992 | 10,13 m | ídem |
| Formosa, 31/7 al 2/8/1982 | 9,10 m | ídem |
| Alberdi (enfrente), 10 al 14/6/1992 | 10,14 m | una fuente leída: serie diaria de la DMH |

- **Confirmadas: ninguna.** Formosa 1998 (9,46 m) no se acepta: no trae el día. Alberdi marcó 9,45 m del 7 al 10/5/1998.
- **Sin resultado:** Rosario 1990-95, 2000-02 y 2011-13, y Clorinda y Asunción en 1990.
- **Control:** tres máximos de la prensa (Clorinda 30/5/1983, Asunción 29/5/1983, Concepción 20/5/1992) coinciden al centímetro con la serie guardada.
- **Alberdi desde 1988** quedó en `data/alturas_alberdi.json`: es control y, hasta 2005, sirve para la fecha de Formosa. Hasta octubre de 1999 acompaña a Formosa; después su escala marca cerca de un metro menos, hasta diciembre de 2009. No es una copia exacta de Formosa.
- **Fecha en que Formosa dejaría de subir:** con Alberdi hasta 2005 hay 8 casos en 6 temporadas, en lugar de 6 en 4. Los nuevos tardaron 21 días (1992) y 18 (1997/98). El rango pasa de 13 a 18 días a **13 a 21**: del 7 al 15 de enero en lugar del 7 al 12. No mejora la puntería: muestra que el rango corto era demasiado angosto. Se pudo probar en 2 temporadas y acertó 1. La página usa este rango, sin porcentaje.

### Cuando falta la última lectura de un puerto
`completar.py` parte de la última lectura del puerto y le suma lo que cambiaron los vecinos. Se midió escondiendo lecturas que existen, siempre al final, en temporadas que la cuenta no vio (ni las dos de al lado). Error medio en cm con el río alto:

| Puerto | 1 día | 3 días | Repetir la última, 3 días | Se completa hasta | Margen a ese límite |
|---|---|---|---|---|---|
| Corrientes | 3,3 | 4,9 | 24,2 | 7 días | 13 cm |
| Paso de la Patria | 3,7 | 3,9 | 29,3 | 7 días | 12 cm |
| Itatí | 4,5 | 6,8 | 34,0 | 5 días | 15 cm |
| Clorinda | 2,1 | 2,8 | 15,0 | 7 días | 13 cm |
| Formosa | 2,1 | 4,4 | 19,7 | 4 días | 14 cm |
| Asunción | 1,8 | 3,2 | 12,4 | 7 días | 10 cm |
| Concepción | 2,4 | — | — | 1 día | 8 cm |
| Rosario (Paraguay) | 1,9 | 4,7 | 11,1 | 3 días | 15 cm |

- **Límite fijado antes de mirar:** 8 de cada 10 veces tiene que errar 15 cm o menos, en el peor de tres grupos (todos los días, río alto, esta crecida). Después de medir se recortó a 7 días como mucho, para ser más prudentes, y se pidieron 5 temporadas o más.
- No se completa Puerto Iguazú, Posadas ni Itá Ibaté: ninguna forma alcanza. El promedio histórico del día erra 1 a 4,5 m.
- **Efecto en el pronóstico**, con el dato de un vecino escondido 1, 3 o 5 días: con la altura deducida el error queda casi igual que con el dato (Corrientes sin Paso de la Patria, a 7 días: 17 cm; con la cuenta que no lo usa, 28). Por eso está en uso. Con Concepción faltando 5 días es donde más pierde (Clorinda a 14 días: 20 cm en lugar de 17; sin el dato, 28), pero ahí el límite es 1 día.
- **Caso real:** Rosario no publicó del 12 al 14/12/2026. Rehechos dos de esos días con la altura deducida, el pronóstico erró 38 y 33 cm en Formosa en lugar de 51 y 54, y 34 y 34 en Clorinda en lugar de 51 y 55. Son solo dos días. El pronóstico de hoy no cambia: no falta ninguna lectura.
- La lectura de la propia ciudad no se deduce: en Formosa empeora a 1 y 3 días. En Corrientes, Clorinda, Itatí y Paso de la Patria mejoraría; queda anotado.

## Los 7 cm de Formosa (30/12/2026)
El INA copia la lectura de Prefectura de las 7 h; Copernicus muestra la de las 9 h.
| 30/12 | 3 h | 6 h | 7 h | 9 h | INA |
|---|---|---|---|---|---|
| Prefectura | 10,58 | 10,60 | **10,68** | 10,61 | **10,68** |

El río no sube 8 cm en una hora y baja 7 en dos: la de las 7 h se toma distinto. No se sabe cómo (otra regla, otro lugar u otra persona) ni cuál es la buena.
Fuentes de esa tabla: El Comercial (7 h), Prensa Libre Formosa y RíoAlert (6 h), captura de Copernicus (9 h). Las notas se vieron en el buscador; no se pudieron abrir.

### Pruebas
**1. No es solo un día ni el paso de las horas.** Las otras lecturas quedan 7 a 8 cm abajo de la del INA:
| Día | Prefectura, otras horas | INA |
|---|---|---|
| 28/12 | 10,32 (6 h) | 10,40 |
| 29/12 | 10,43 (0 h) · 10,48 (9 h) · 10,52 (15 h) | 10,55 |
| 30/12 | 10,60 (6 h) · 10,61 (9 h) | 10,68 |

A las 15 h del 29 el río, subiendo, todavía no llegaba al 10,55 que el INA fecha a las 0 h.
**2. Viene de antes.** La Red Hidrológica (serie 6512, lecturas a las 0 y a las 12 h) da menos que el INA desde febrero de 2025: 16 a 28 cm en 2025, 6 en junio y 10 a 11 en agosto y septiembre de 2026. En 2023 daban lo mismo. Llega hasta el 30/9/2026: no sirve para diciembre.
**3. Pasa solo en Formosa.** La misma comparación en Corrientes, Clorinda e Itatí da 0 a 2 cm (mediana). Los días en que las lecturas de las 0 y las 12 h son distintas, el INA copia la de las 0 h: Corrientes 85 de 108 (2026), Itatí 101 de 138 (2026), Clorinda 61 de 75 (2025).
**4. No es un promedio ni otra serie.** La serie suelta (57) y la media diaria (26299) dan el mismo número. El sensor automático (6951) marcó 10,60 a las 0 h, 10,61 a las 4 h y 10,65 a las 8 h del 30/12: no tiene ningún salto. El cero de la escala no está publicado.

### Lo que no se sabe
- Cuál de las dos lecturas de Formosa es la buena, y por qué difieren.
- La lectura de las 7 h del 28 y 29/12: no apareció. La hora 7 h está vista un solo día, en el buscador.
- Si el récord de 1983 (10,73) se midió como la de las 7 h o como las otras. Con una faltan 5 cm y con la otra 12: **no dar esa cuenta como exacta.**
- La hora de Paso de la Patria y Posadas. La tabla de Prefectura no contesta desde acá.

## El pasado, día por día (30/12/2026)
Medido con `scripts/medir_pasado_diario.py`. Una corrida por día, **después de las 17:30 de Argentina**: antes falta el caudal de ayer.

### Qué alimenta cada columna
| Dato | Fuente (la misma de la historia) | Sale | Mirar para atrás |
|---|---|---|---|
| Alturas: Corrientes, Clorinda, Formosa, Itatí, Paso de la Patria, Itá Ibaté, Iguazú, Posadas | INA, media diaria; si falta, la suelta (`SERIES` de `bajar_alturas.py`) | al día siguiente 95 % de los días (2025-26; Clorinda 83 %, porque el INA no publicó 79); máximo visto, menos de 7 días | 15 días |
| Asunción, Concepción, Rosario | DMH, primera página | el mismo día a la mañana | 15 días |
| Yacyretá | INA 26685 | al día siguiente | 15 días |
| Los 13 caudales de Brasil | ONS, archivo del año | al día siguiente, hacia las 14:15 | todo el año (ya viene en el archivo); el año anterior, una vez por mes |
| Lluvia, 14 zonas | NASA POWER | 3 días (entre 2 y 3) | hasta el último mes provisorio: 100 días |

**No entran nunca:** Encarnación por Posadas, EBY por Yacyretá, ANA, alturas deducidas, prensa, sensores, Copernicus, Open-Meteo en lugar de la NASA. Son otra medición: meten un escalón.

**La lluvia de ayer no existe ayer.** Queda vacía y se llena sola 2 o 3 días después.
**La NASA cambia de modelo sola:** hasta noviembre es definitiva (`MERRA2`) y desde el 1/12/2026 provisoria (`GEOSIT`). Lo dice `header.sources` de cada respuesta. Pedir los meses por separado: si se mezclan, no se sabe cuál es cuál. Cuando pasa a definitiva, se reemplaza el mes entero.

### Estados de un día
1. **Vacío:** no llegó. Se deja `null`, nunca 0, ni repetido, ni deducido. Se vuelve a pedir en cada corrida.
2. **Provisorio:** llegó. Si la fuente lo cambia, vale el nuevo y se anota el viejo, el nuevo y cuándo.
3. **Firme:** alturas y caudales, a los 15 días; lluvia, cuando es `MERRA2`. Desde ahí no se pisa: un cambio va a `correcciones_datos.json` como "la fuente se corrigió".
4. **Dudoso:** saltó un control. Se guarda igual, con el motivo. No se borra solo.
Si a los 15 días no llegó, se sigue pidiendo una vez por mes.

### Controles
| Control | Límite | Qué se hace |
|---|---|---|
| Rango | alturas −3 a 50 m (DMH −3 a 13); caudal 0 a 90.000; lluvia desde 0 | vacío |
| Pico suelto: contra el valor del medio de 7 días, con los 3 de después ya puestos | 1,5 m; Iguazú 10 | vacío (regla de siempre). Antes de tener esos 3 días, solo dudoso |
| Salto de un día (m) | Corrientes 0,6 · Clorinda 0,5 · Formosa 0,7 · Itatí 1,1 · Paso 0,7 · Itá Ibaté 1,2 · Iguazú 7 · Posadas 0,7 · Asunción 0,45 · Concepción 0,6 · Rosario 0,55 | dudoso |
| Vecinos: cambio contra el deducido (m) | Corrientes 0,35 · Clorinda 0,25 · Formosa 0,56 · Itatí 0,48 · Paso 0,31 · Itá Ibaté 0,98 · Asunción 0,28 · Concepción 0,31 · Rosario 0,34 | dudoso |
| Quieto | 4 días iguales y un vecino se movió 15 cm | dudoso |
| Copia | 6 días con la misma diferencia con un vecino (1 cm) y el río se movió 30 cm | dudoso |
| Caudal de un día a otro (veces) | Itaipú sale 1,3, entra 1,35 · Porto Primavera 1,55 · Yacyretá 1,45 · Paranaíba 2,35 · Paranapanema 2,8 · Iguazú 4,6 · Tietê 4,1 · Ivaí 3,3 · Piquirí 4,5 · Amambai 2,3 · Iguatemi 1,85 · Ivinhema 1,5. El Grande, solo rango | dudoso |
| Lluvia: falta un punto de la zona | todos los puntos | vacío |
| Lluvia contra MERGE | 50 mm o más y más del triple del máximo de MERGE en ese día y los dos de al lado | dudoso |

**Falsas alarmas, por año (2022-2026):** Corrientes 1,2 · Clorinda 0,7 · Formosa 0,8 · Itatí 3,4 · Paso 2,8 · Itá Ibaté 2,4 · Iguazú 0,2 · Posadas 0 · Asunción 0,4 · Concepción 1,2 · Rosario 0,6. Caudales, 0 a 0,8 cada uno. En la crecida (nov-dic): 4 marcas en 11 puertos, ninguna en las 7 ciudades. Los límites de salto se eligieron con toda la historia: pueden dar algo más.
**Qué se ve:** un error de 1 m, casi siempre (Itá Ibaté 6 de 10; Iguazú, nunca). Uno de 30 cm, 9 de 10 en Clorinda y 7 de 10 en Asunción; en Formosa y Posadas, ninguno. **Una fecha corrida un día no se ve.** La copia de Clorinda de 2026 se marca al cuarto día; quedan marcados 18 de 76 días: al ver una, revisar todo el tramo.
**Lluvia:** 11 días marcados en 5,8 años, 5 de ellos este diciembre. No es seguro que la equivocada sea la NASA.

### Prueba día por día
- **1/6 al 28/12/2026, 211 días, 8 puertos del INA:** 208 al día siguiente, 2 a los 2 días, 1 entre 3 y 5. Igual a lo guardado: todos.
- **Desde el 1/1/2025, 727 días:** entre 689 y 691 al día siguiente. Clorinda, 607 y 79 que el INA nunca publicó.
- **Lo que esta prueba no ve:** el INA guarda solo la última vez que tocó cada lectura. No se puede saber cuántas corrigió. Las demoras son un techo.
- DMH y ONS no dicen cuándo cargaron: no se pudieron simular. Vueltos a bajar, los 45 días de la DMH y los caudales 2025-26 son iguales a lo guardado. La lluvia 2025-26 cambia 0,1 mm como mucho, por redondeo.

## La nota de 1 a 10
Puesta el 30/12/2026 por el coordinador, con una escala escrita antes de ver los resultados. **Los cortes no se cambian:** la próxima nota usa los mismos. Sale de `data/prueba_1998.json`, con lluvia típica; vale la más baja entre "todas las temporadas" y "esta crecida".

| | 3 días | 7 | 14 | 30 |
|---|---|---|---|---|
| Corrientes | 8 | 7 | 5 | 3 |
| Paso de la Patria | 7 | 7 | 5 | 3 |
| Itatí | 5 | 5 | 4 | 3 |
| Clorinda | 5 | 4 | 3 | 1 |
| Formosa | 7 | 4 | 4 | 1 |
| Asunción | 5 | 3 | 3 | 1 |

Datos: 8. Claridad: 7 (la puso un agente, no vecinos). La altura de hoy es una medición: no lleva nota.

### La escala
**Cuatro medidas por plazo.** Error = el que no se pasó 8 de cada 10 veces, en cm.

| Puntos | Error a 1-3 días | 7 días | 14 días | 30 días | Menos error medio que el mejor rival | Cayó en el rango que prometía 8 de 10 | Acertó si subía o bajaba* |
|---|---|---|---|---|---|---|---|
| 9 | hasta 10 | hasta 20 | hasta 40 | hasta 60 | 40 % o más | 78 % o más | 90 % o más |
| 7 | hasta 15 | hasta 35 | hasta 60 | hasta 100 | 25 % o más | 70 % o más | 80 % o más |
| 5 | hasta 25 | hasta 50 | hasta 90 | hasta 150 | 10 % o más | 60 % o más | 70 % o más |
| 3 | hasta 40 | hasta 80 | hasta 130 | hasta 200 | algo mejor | 50 % o más | 60 % o más |
| 1 | más | más | más | más | igual o peor | menos | menos |

*Solo días en que el río cambió 5 cm o más. En 1-3 días se usa el día 3.

**Cómo se arma cada nota**
1. Promedio de las cuatro medidas, para abajo, sin pasar de la peor más 2.
2. Se saca aparte para: todas las temporadas no vistas, 1983, 1998, 2016, 2026 y esta crecida. **Vale la más baja** entre "todas" y "esta crecida"; 1983, 1998 y 2016 se muestran al lado. Si alguna de esas tres queda 3 puntos o más abajo, se resta 1.
3. Topes: menos de 8 temporadas, 7 como mucho. Río más alto que todo lo probado, 4 como mucho desde el día 7. Si un plazo no se pudo medir: "sin nota", no un número.
4. 10 solo si las cuatro medidas dan 9, en 8 temporadas o más y también en esta crecida.
5. Un grupo de ciudades vale lo que su ciudad más floja, y se la nombra.

**Notas aparte: 8.** Corrientes/Paso/Itatí y Formosa/Clorinda/Asunción, en cuatro plazos cada uno. Posadas no lleva pronóstico: sin nota.

**Datos** (1 punto cada una, mínimo 1): altura de hoy de menos de 36 h; caudales al día o con su fecha; dos fuentes comparadas en altura; en caudal; en lluvia; error de cada dato medido; lo deducido, probado tapando datos; un dato falso puesto a propósito se detecta; cae una fuente y la página sigue avisando; Bermejo y Pilcomayo con caudal al día.

**Claridad** (igual, en celular): altura y rumbo sin deslizar; por qué, pegado a la curva; ningún número con dos valores; toda fecha con rango; ningún % por debajo de 8 de 10 a la vista; toda cifra con unidad; sin palabras técnicas; R7 en menos de dos pantallas; dice qué no se sabe; sin texto repetido. Las notas de claridad las pone un agente, no vecinos: decirlo.

**Mejora contra la primera versión:** cuánto bajó el error medio en los mismos días, en % y en cm, por plazo y grupo. Menos de 5 %: "igual". Si empeoró, se escribe. No se resume en un solo número.

**Nota única:** si Marcos la pide, es la **más baja de las que afectan a su ciudad a 7 días, datos y claridad**, siempre con la tabla al lado. Nunca el promedio.

## Las series y sus escalas
- Alturas diarias del INA desde 1981; Formosa desde 2006. Sobre 7 m en Corrientes hay 12 temporadas: 1983, 1984, 1987, 1990, 1992, 1997, 1998, 1999, 2014, 2016, 2024 y 2027 (cada una lleva el año en que termina).
- **Escalas viejas:** la diferencia media entre puertos vecinos cambia entre −0,29 y +0,34 m a lo largo de los años, sin escalones, en los puertos argentinos. **Rosario (Paraguay) sí tuvo la escala corrida** cerca de un metro entre 1990 y 1995 y entre 2000 y 2002 (ver "Calidad de los datos"). No lo confirmó ningún organismo.
- Hay lecturas en 86 a 100 % de los días de cada lustro. En Itá Ibaté, 73 % entre 2015 y 2019.
- El INA publicó el 29/12/2026 la lectura del 28: el atraso que supone la prueba es el real.
- La curva altura-caudal hasta 6,5 m y los márgenes del balance simple (`calibracion.json`) se ajustaron antes y no tienen un script que los repita. Más arriba salen de `medir_contraprueba.py`. No entran en el pronóstico de altura.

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
| Tietê | 1000 m³/s | 27 cm a 18 días (58 %) |
| Paranapanema | 2300 m³/s | 71 cm a 15 días (72 %) |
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

### Cómo quedó en el programa (`scripts/sumar_dias.py`)
Cuatro cosas son distintas de la propuesta de arriba:
- **Lo dudoso no entra** (pedido del dueño): queda anotado aparte. Un salto entra solo cuando los tres días siguientes lo confirman. Para un caudal alcanza con que no pase 1,5 veces su límite contra el valor del medio de esos 7 días: una maniobra de la represa que dura un día es real.
- **Corre en cada actualización,** no a las 17:30: así no depende de un horario que GitHub puede saltear. Lo que a esa hora todavía no salió, entra en la siguiente. No baja nada: usa los 45 días de `data/insumos.json` (la lluvia, 135).
- **La lluvia queda firme a los 100 días,** sin mirar si la NASA ya la pasó a `MERRA2`: ese dato no se guarda.
- **No está hecho:** comparar la lluvia con MERGE, ni dejar vacío el día en que falta un punto de la zona.

Simulado día por día con la historia de 2026 (359 corridas, 39 series): 42 días marcados alguna vez. Quedaron afuera 2, los dos de Itá Ibaté, por quieto. Ningún valor distinto de la historia. Un año ocupa unos 256 KB. Con y sin los días sumados, la página publica lo mismo: 0 diferencias. Si la cuenta los leyera, con los datos de hoy tampoco cambiaría nada.
