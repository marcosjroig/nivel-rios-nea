# Reglas de cálculo y de texto

Este archivo manda. Lo leen las personas, las herramientas de IA y **también el programa**: el bloque `json` de abajo es la configuración real (`scripts/reglas.py` lo carga en cada corrida). Si cambiás un número acá, cambia la página.

## 1. Qué se mira, en este orden
1. **El río hoy:** altura en cada ciudad y cuánto cambió en 1, 3 y 7 días. Fuente: INA.
2. **Lo que viene de arriba:** caudal de Yacyretá, Itaipú, Iguazú y Paraguay, y los días que tarda en llegar.
3. **El afluente del afluente:** 14 cuencas (`data/subcuencas.json`). De cada una: lluvia que cayó, lluvia normal para la fecha y lluvia prevista. Del lado de Brasil también el caudal diario de los ríos (ONS), con el Ivaí y el Piquirí medidos en sus últimos puestos, y el del Alto Paraguay en Porto Murtinho (ANA). Los demás afluentes del Paraguay no tienen caudal oficial al día: ahí solo se usa la lluvia, y se dice.
4. **La historia:** 78 crecidas desde 1970 y la lluvia diaria desde 1981.
5. **El Niño:** índice ONI de NOAA. Se compara la lluvia, la altura el mismo día del año y lo que hizo el río después, contra los otros El Niño fuertes (`fuerte_oni`) y contra los años sin El Niño.
6. **Noticias:** solo dan contexto o un dato que ninguna fuente oficial tiene. Nunca cambian un cálculo.

## 2. Cómo se calcula
1. **Hasta dónde se habla.** Lo pidió el dueño de la página y manda sobre lo demás:
   - **Días 1 a 16, "Pronóstico"** (`pronostico_dias`): altura, margen y en qué parte de los casos acertó. La lluvia prevista llega hasta el día 16, pero acierta bien solo la primera semana.
   - **Días 17 a 30, "Lo que puede pasar"** (`horizonte_maximo_dias`): sin altura exacta ni fecha única. Se dan tres casos (llueve poco, lo normal o mucho), de medio en medio metro (los bordes se redondean hacia afuera, para que el porcentaje siga valiendo), y la chance de que casi no baje si se pudo medir.
   - **Después del día 30:** no se dibuja la curva. Para "bajó un metro" y "bajó de la marca" sí se da una **fecha estimada, siempre con su rango y con cuánto se cumplió**, mirando hasta el día 120. Lo pidió el dueño: "más de un mes" no alcanza. Ver "La fecha estimada".
2. **Una cuenta por ciudad** (`modelo`): Corrientes, Paso de la Patria, Itatí, Clorinda y Formosa tienen la suya. Mira cuánto cambió el río ahí y en los puertos cercanos, la altura del otro río, la lluvia caída en los afluentes y la que falta caer, la época del año y El Niño. Aprende de lo que pasó en todos los días de río alto desde 1981.
   En **Clorinda**, con el río a menos de `aprende_rio_alto_m` metros de la marca o más alto, se usa una cuenta que aprendió solo de días así, porque erró menos. En las otras ciudades se probó y erró más: no se usa.
   **Clorinda y Formosa** miran además el río Paraguay más arriba (`paraguay`: Concepción, Rosario y Asunción, de la DMH). Se sumaron porque bajan el error; Alberdi se probó y no lo baja.
3. **Asunción** copia los cambios esperados en Clorinda. Se copian los cambios, nunca las alturas. La altura es la oficial de Paraguay (DMH); si es más nueva que la de Clorinda, se copian los cambios desde ese día. **Posadas** no lleva pronóstico: la altura la maneja la represa.
4. **Respaldo:** si falta un puerto de Paraguay, Clorinda y Formosa vuelven a la cuenta que no los usa (`sin_paraguay`), y se dice. Si a otro puerto vecino le falta el dato o está atrasado más de `atraso_maximo_dias`, se usa otra cuenta que no lo necesita, con su propio error medido. Un hueco de hasta `hueco_maximo_dias` se completa con una recta entre las dos lecturas. Si a un puerto vecino le faltan las últimas lecturas, primero se deducen con los puertos de al lado (`completar.py`), solo hasta los días medidos en `data/completar.json`; se avisa que es deducido y con qué margen. La altura de la propia ciudad nunca se deduce.
5. **Día de lluvia sin dato:** no cuenta como 0. Se completa con lo normal, y si faltan más de `lluvia_faltante_dias` se avisa.
6. **Dato nunca visto:** la lluvia más rara que `tope_dato_raro` (en desvíos) cuenta como ese tope. A lo que ya subió el río **no** se le pone tope: es una medición, y recortarla dejaba corta la cuenta.
7. **Dos fuentes que no coinciden** (`lluvia_que_no_coincide_mm`): se usa la misma de siempre, la que se probó con los otros años, y se avisa en la explicación. No se descarta un dato porque parezca raro.
8. **La prueba se hace parado en cada día de río alto,** sin saber si ese día era el pico, sin conocer la lluvia que venía y sin mirar esa temporada ni las vecinas. Cada temporada pesa igual.
9. **Fuera de lo probado no hay porcentaje:** ni con el río más alto que en todos los años medidos, ni a más de `probado_desde_m_bajo_evacuacion` metros por debajo de la marca de evacuación. El texto dice "en los años que probamos", nunca "nunca se midió": Formosa ya estuvo más alta en 1983, antes de la serie que usamos.
10. **La cuenta que aprende sola** (la computadora mira años pasados y ajusta el peso de cada dato):
    - Aprende de días a menos de `probado_desde_m_bajo_evacuacion` metros de la marca de evacuación. Si la ciudad tiene `aprende_rio_alto_m`, con el río más alto que ese corte usa otra, aprendida solo de días así. Hoy, solo Clorinda (y Asunción, que la copia): en las demás esa idea erró más.
    - **Una cuenta más complicada se pone solo si gana** en temporadas que no vio, en todos los plazos o sin empeorar ninguno, y si la mejora es más grande que lo que cambia de una temporada a otra. Lo que tenga para elegir (cuánto frenar, desde qué altura aprender) se elige sin mirar la temporada que se prueba.
    - No se reentrena sola. Se rehace una vez por año, después de la crecida, o si cambia una fuente. Se corre todo junto: cuenta, prueba y porcentajes.
    - La página tiene que dar lo mismo que el entrenamiento: hay una prueba que lo revisa.
    - Se explica siempre qué miró, cómo se probó, cuánto erró y de dónde sale cada dato. No se le dice "inteligencia" ni se promete de más.
    - Un dato nuevo entra solo si es gratis, si ya está publicado el día que se usa y si baja el error.
11. **Un afluente "crece" o "afloja"** según su caudal de la última semana si hay medición. Si no hay, según la lluvia por día: últimos 10 días más el pronóstico de 7, contra los 20 días anteriores.
12. Entre ciudades se comparan caudales o cambios, nunca alturas. Cada puerto tiene su propio cero.

### La contraprueba
Es la cuenta al revés: el río está así en Corrientes, ¿de dónde vino el agua? Sirve también para pescar un dato malo. Los números están en `data/contraprueba.json` y la medición en [docs/METODO.md](docs/METODO.md).
1. **Cuánta agua pasa por Corrientes no se mide todos los días:** se calcula con la altura. La curva publicada se queda corta sobre 6,5 m; ahí usamos la suma de los ríos.
2. **Se reparte** entre el Paraguay y el Paraná, y dentro del Paraná entre Itaipú, el Iguazú y el resto. Se usa el agua que salió de cada lugar hace los días que tarda en llegar, no la de hoy.
   - **Con el río alto el agua tarda más.** Hasta Corrientes, con menos de 5,5 m (`high_from_m`): 2 a 5 días desde Yacyretá, 3 a 7 desde Itaipú y desde el Iguazú. Con 5,5 m o más: 3 a 7 desde Yacyretá, 4 a 8 desde Itaipú y desde el Iguazú.
   - Esos días salen de un solo lugar (`travel` en `data/contraprueba.json`): la tabla, los textos y el reparto dicen siempre lo mismo. Nunca se escriben a mano en un texto. El pronóstico de altura no los usa.
   - **La lluvia no es el agua de la represa.** El tiempo de cada región se cuenta desde que llueve, y sale del mismo lugar (`rain`). La lluvia del Iguazú tarda 5 a 9 días en verse en Corrientes: más que el agua que ya pasó por sus represas. "Alto Paraná" incluye Misiones, que está más abajo que Itaipú: por eso esa lluvia puede llegar antes (1 a 8 días) que el agua de Itaipú (4 a 8). La del Paraguay se reparte en dos semanas.
3. **Todo va con su margen:** 8 de cada 10 veces cayó ahí adentro. En crecida, el total ±5 %, el Paraná ±8 % y el Paraguay ±21 %. Si los ríos y la altura no cierran, el margen se abre y se dice.
4. **El Paraguay se toma de Formosa,** no de Clorinda, que con el río alto da de más.
5. **Quién lo hizo subir** se dice solo si en 7 días el agua cambió más de 5 % (`change_margin_rel`). Si no, "cambió poco".
6. **Un dato es "dudoso"** por uno de cuatro motivos:
   - **Falta.** Itaipú y el Iguazú publican un día más tarde: eso no es faltar.
   - **Es imposible** para ese río.
   - **No cierra:** se aparta 20 % o más de lo que dicen dos testigos distintos, uno de río arriba y otro de río abajo, los dos para el mismo lado.
   - **Está repetido:** el mismo número 3 días o más, mientras los vecinos se movieron 12 a 14 %.
7. **Hacen falta dos testigos.** Con uno solo no se sabe quién está mal, y no se le echa la culpa a nadie. Falsa alarma: 1 de cada 100 días. Un error chico, de 15 %, no se ve.
8. **El dato que falta se deduce** con los ríos vecinos y lleva siempre "deducido, no medido" y su margen. Si no alcanza, se dice.
9. No cambia el pronóstico de altura. Si la contraprueba falla, la página sigue sin ese bloque.

### El Alto Paraná
Todo lo que baja de Brasil pasa por Itaipú. La página dice de qué río viene (`basin.upper_parana`).

1. **Se suman los ríos que llegan a Itaipú, cada uno con los días que tarda:** el Paraná en Porto Primavera, el Paranapanema, el Ivaí, el Piquirí y los de Mato Grosso do Sul. Lo que nadie mide se calcula y se dice.
2. **La suma tiene que dar lo que Itaipú dice que entra.** Si se separan más que otras veces, se avisa.
3. **Porto Primavera ya trae el Paranaíba, el Grande y el Tietê.** Nunca se suman de nuevo: sería contar la misma agua dos veces.
4. **Adelanta 7 días lo que soltaría Itaipú,** siempre con el margen al lado. No sabe si va a llover más ni qué harán con las compuertas.
5. **En crecida, Itaipú casi no puede guardar agua:** lo que entra, sale en horas. Nunca decir que "la represa frena la crecida".
6. **En Itatí esos ríos entran en la cuenta de 5 a 14 días,** porque bajaron el error en años que la cuenta no había visto. En Corrientes y Paso de la Patria no lo bajaron con el río alto, y no entran.

Los números están en docs/METODO.md, "El Alto Paraná".

### Dos fuentes del mismo dato
1. **Manda la de siempre,** la que se probó con los otros años. La otra se baja igual, en cada vuelta, y se comparan los días que publicaron las dos.
2. **La otra la reemplaza solo si se cumplen tres cosas** (`respaldo`): la de siempre está vieja, la otra trae un dato más nuevo, y venían coincidiendo (5 días o más, con 10 % o 10 cm de diferencia como mucho). Nunca se mezclan en una misma serie.
3. **Queda anotado** en `fetch_log` cuánto se diferencian y cuál se usó. Hoy:

| Dato | De siempre | La otra | Se diferencian |
|---|---|---|---|
| Lo que entra a Yacyretá | INA | Resumen diario de la EBY | 1 % |
| Altura en Posadas | INA | Encarnación, enfrente (Armada y puertos de Paraguay, por la DMH) | 1 cm |
| Caudal del Iguazú | INA, Andresito | ANA de Brasil, Cataratas | 17 %: solo se compara, no reemplaza |

4. **Solo de la EBY** salen el agua que suelta el vertedero de Yacyretá y el nivel del lago. Lo que entra es el cálculo de la represa para ese día, no una medición.
5. **Lo que no se puede leer solo no se usa.** Probado el 29/12/2026:
   - Itaipú: el boletín es un PDF en `itaipudigital.sharepoint.com`, bloqueado en la red donde se probó. Sigue la ONS.
   - Prefectura Naval Argentina: `contenidosweb.prefecturanaval.gob.ar/alturas` cortó la conexión.
   - EBY argentina (`www.eby.org.ar`): certificado incompleto; no se saltea la seguridad.
   - Armada de Paraguay (`www.armada.mil.py`): no respondió. Sus alturas ya llegan por la DMH.
   - SGB de Brasil (`sace.sgb.gov.br`): bloqueado. INMET (`apitempo.inmet.gov.br`): respuesta vacía. SIMEPAR: pide comprobar que uno es una persona.

### Cuánto acierta: el porcentaje
1. **"80 % seguro" quiere decir una sola cosa:** al probar la cuenta con otros años, 80 de cada 100 veces la realidad cayó dentro de lo que se muestra. No es una opinión ni un puntaje.
2. **Se muestra el número más bajo** entre tres: todos los años, los días con el Paraguay alto y esta crecida. Así es verdad también ahora.
3. Se redondea para abajo, de `redondeo_pct` en `redondeo_pct`. Nunca se muestra más de `maximo_pct` %.
4. **Se ve siempre,** sin tocar nada, en las tarjetas, también en el celular. Si no se pudo medir, la tarjeta dice "sin %" y por qué.
5. Tres casos: una **medición** no lleva porcentaje; un **cálculo probado** lo lleva; un **cálculo que no se pudo probar** lo dice, sin inventar un número.
6. **No se ensancha el margen para llegar a un porcentaje lindo.** Es preferible "50 % seguro" cierto. Si en esta crecida la cuenta erró más que en otros años, el margen se abre hasta cubrir esos errores. Y a más días crece por lo menos en proporción, hasta el día 14 (`esta_crecida_hasta_dia`): si a 3 días erró 40 cm, a 6 no puede decir menos de 80.
7. **La chance de una fecha** ("4 de cada 10") sale de simular muchos caminos del río y contar en cuántos ya bajó. Se muestra solo si en cada grupo (dijo 1 a 3, 4 a 6 y 7 a 9 de cada 10) hay `temporadas_minimas` temporadas o más, y lo que dijo y lo que pasó no se separan más de `desvio_maximo_de_la_chance_pct` puntos.
8. **El rango de fechas** va desde que la chance llega a 1 de cada 10 hasta que llega a 9 de cada 10. Si el final no entra en 30 días, el rango sigue igual, hasta el día 120, y se dice cuánto se cumplieron rangos así.
9. **No se achica un rango para que quede lindo.** Se achica si acierta lo mismo.

### La lluvia: cuánto creerle
- **La que ya cayó** sale de la NASA: un modelo corregido con mediciones. Sirve para sumar semanas y cuencas enteras, no para decir cuánto llovió un día en un lugar: puede poner la tormenta al lado de donde fue.
- **La prevista** es buena a 3 días, regular a 7 y mala después del día 8: ahí erra más que suponer lo normal. Se usa igual en la cuenta del río hasta el día 16, porque probada con crecidas viejas ayuda más de lo que molesta.
- **La comparamos con otros servicios** (`scripts/servicios_lluvia.py`): la NOAA de Estados Unidos, MET Noruega (que usa el modelo europeo) y el SMN argentino. **El número que se muestra es el promedio de la NOAA y MET Noruega,** porque erró menos que cada uno por separado. Si falta uno, va el otro; si faltan los dos, Open-Meteo. Al lado va siempre entre cuánto y cuánto dan todos, y la chance medida. "Entre 15 y 70" es lo que dicen los servicios, **no un margen**: cuando se esperaban 15 mm o más, lo que cayó quedó ahí adentro solo 1 de cada 3 veces, y la mitad de las veces cayó menos.
- Todos se comparan en los mismos días (los 3 o 7 que siguen a hoy, de medianoche a medianoche de Argentina), las mismas zonas y en mm. Del SMN hay solo la estación de la ciudad.
- Coinciden si todos dan poca, algo o mucha, o si se llevan 15 mm o menos.
- **En la sección de lluvia,** debajo de las barras, una frase para la ciudad elegida: cuánto, entre cuánto y cuánto dan los servicios, y la chance. Hay una sola fila "Río Paraguay": la que le llega a esa ciudad.
- **La chance de lluvia** ("media", "fuerte", con los cortes de `lluvia_3_dias_mm`) sale del promedio de la NOAA y MET Noruega, a 3 y 7 días desde mañana. Se muestra solo donde acertó más que mirar cuántas veces llovió en esa época del año. Va de 5 en 5, entre 5 y 95: "5 %" quiere decir 5 o menos.
- **La cuenta de la altura sigue con Open-Meteo.** Se probó cambiar de servicio: mueve menos de 2 cm el error a 7 días y ninguno gana en todas las ciudades y plazos. No se cambia.
- **Si Open-Meteo no responde:** vale su dato de hoy o de ayer. Si es más viejo, los primeros 7 días salen del promedio de la NOAA y MET Noruega, y después va la lluvia típica del mes. La página lo dice. Si rechaza por exceso de pedidos, no se le insiste en esa vuelta.
- **Después del día 16** se supone lo que llueve normalmente en ese mes, con o sin El Niño según cómo estemos. Copiar la lluvia de los El Niño más fuertes erró más: no se usa.
- **Un día sin dato no es un día seco.** Se completa con lo normal, o no se da el número.
- **A cada ciudad, solo la lluvia que le llega.** La del Tebicuary entra al río más abajo de Formosa: no cuenta para Asunción, Clorinda ni Formosa.
- **Cuánto tarda la lluvia en verse en el río** está medido con lluvias desde 1981 y sale de un solo lugar (`travel.rain` en `data/contraprueba.json`).
- **Todos los días se guarda lo que cada servicio preveía** (`data/lluvia_prevista_guardada.json`). Así vamos a poder medir a Open-Meteo, que es el que muestra la página y todavía no pudimos probar.
- Si un servicio falla, se sigue con los otros y queda anotado en Fuentes. Un servicio con más de `dato_viejo_horas` sin renovarse no se usa.

### La fecha estimada
Para "habrá bajado 1 metro" y "bajará de la marca de evacuación". Campo `estimate` de la página, cuenta en `scripts/fechas.py`.
1. **Se simulan cientos de caminos del río.** Cada uno es la cuenta de hoy más un error que la cuenta cometió, de punta a punta, en un día de otro año. Así entran las lluvias que nadie esperaba y las bajadas lentas que pasaron de verdad. Cada temporada pesa igual.
2. **La fecha es el día en que la mitad de los caminos ya bajó.** El rango va desde que bajó 1 de cada 10 hasta que bajaron 9 de cada 10.
3. **No contradice a la curva.** Si la curva dibujada cruza esa altura, la fecha es ese día. Si no la cruza, la fecha cae después del dibujo. La marca nunca va antes que el metro si está más abajo.
4. **Hay tres formas de decirla:**
   - con rango entero: "hacia el 10 de febrero, entre el 12 de enero y el 22 de marzo";
   - sin final, si el rango pasa de los 120 días que se miran: "como pronto el …, y puede tardar más de cuatro meses";
   - sin fecha, si en 120 días no baja ni la mitad de los caminos: "después del …", con la chance de que pase antes si se pudo medir.
5. **Qué tan segura es:** cuántas de cada 10 veces la fecha real cayó en el rango. Vale el número más bajo entre todos los años, el Paraguay alto y los El Niño fuertes. Con menos de 8 de cada 10 se dice "poco segura".
6. **Con el río más alto que en todos los años probados** (hoy Formosa, Clorinda y Asunción) se da la fecha, pero se dice que no hay con qué comprobarla. Nunca un número que no se midió.

**Qué es el puntaje de Brier.** Es la nota de las chances. Si dijimos "7 de cada 10" y pasó, erramos por 0,3; si no pasó, por 0,7. Ese error se multiplica por sí mismo y se promedia: 0 es perfecto, y decir siempre "5 de cada 10" da 0,25. Cuanto más bajo, mejor. Se mira junto con otra pregunta: cuando decimos 7 de cada 10, ¿pasa 7 de cada 10?
- Una cuenta de chances nueva entra solo si baja el Brier en temporadas que no vio. Se mide con `scripts/medir_fechas.py`, que compara con la cuenta anterior y con decir siempre lo que pasó en promedio.
- Los días de una misma crecida no son casos distintos: se cuentan las temporadas.
- **En qué días se toma la nota** (`dias_de_la_chance`): 7, 14, 21, 30, 45, 60, 75, 90 y 120. Antes esa lista también armaba la chance, y por eso tenía el 10 y el 16. Ahora la chance se simula día por día y la lista es solo para tomar nota: se sacaron esos dos para que las dos primeras semanas no pesen de más, y se sumaron 75, 90 y 120.

### La frase de cada ciudad
Va entre los recuadros, debajo de la curva. Es lo más útil que se puede decir y que se cumplió 8 de cada 10 veces o más (`segura_desde`). Son dos tipos fijos, siempre en este orden:
1. **"Seguiría sobre la marca de evacuación por lo menos hasta el 11 de enero."** El día es el anterior al "como pronto" de la tarjeta. Se dice si son `dias_minimos` días o más.
2. **"El 4 de enero estaría entre 7,8 y 9 m."** La altura a `alturas_a_dias` días, con los bordes hacia afuera.

- El acierto se mide en temporadas que la cuenta no vio. Vale el más bajo entre todos los años, el Paraguay alto, los El Niño fuertes y esta crecida, y se redondea para abajo.
- Si ninguna llega a 8 de cada 10, no se muestra ninguna. Si se probó en pocas temporadas, se dice en cuántas.
- No se dice un plazo más largo que los probados. No se ensancha la frase para que acierte más.

### Las dos cuentas: ¿va a bajar?
Una cuenta mira la altura del río, sus vecinos y la lluvia. La otra es la contra-verifica hacia adelante: el agua que ya salió de Itaipú y del Iguazú y todavía no llegó. **Solo se dice "en 10 días, más bajo que hoy" si las dos dicen que baja** y si en otros años eso se cumplió 8 de cada 10 veces o más. Vale el acierto más bajo entre todos los días, las temporadas parejas y esta crecida. Se mide con `scripts/medir_acuerdo.py`. Es para Corrientes, Paso de la Patria e Itatí: a las ciudades del Paraguay no les llega esa agua.
- El porqué va arriba, pegado a la curva: ver "¿Por qué bajaría? Las pruebas".
- Dice si baja, no cuánto.

### ¿Por qué bajaría? Las pruebas
Campo `fall.evidence`, cuenta en `scripts/evidencia.py`. Pegados a la curva van hasta cuatro renglones, siempre en este orden, y lo demás detrás del botón "Ver las pruebas". Ese botón va adentro de "Cómo llegamos a esta conclusión", al final: dos cosas parecidas juntas confunden. Si una ciudad no tiene esa sección, queda debajo de los renglones. Si falta un dato, ese renglón no va. Si falta todo el campo, no se muestra nada.
1. **Ya medido:** cuánta agua menos sale de Itaipú y trae el Iguazú, desde qué día, y entre qué fechas llega. Las fechas salen de `data/contraprueba.json`.
2. **En contra:** lo que sube. El Paraguay, y si no le llega a la ciudad, los ríos de Brasil que traen más.
3. **La lluvia:** cuánta se espera en el Alto Paraná (los cinco afluentes que llegan a Itaipú), cuántas veces se cumplió una previsión así y si el río igual bajaría lloviendo el doble. Si más cerca, en el Iguazú y Misiones, se espera más que lo normal, se dice ahí mismo. Si hoy no hay una previsión que se pueda comparar, este renglón no sale: decir "no la podemos comparar" no le sirve a nadie.
4. **El INA:** qué calcula para los mismos días. Si no coincide, también se dice. Solo da alturas de Corrientes: en las otras ciudades se aclara.

- **Nunca "bajan todos los ríos".** La tabla dice cuáles traen menos, cuáles más y de cuáles no se sabe. Del Bermejo y el Pilcomayo el INA publica la altura al día, no el caudal: se deduce y se dice así. La cuenta de la altura no los mira.
- **Se separa lo medido de lo que falta llover.** Se rehace la cuenta sin una gota más, con la lluvia prevista y con el doble, **en todos los días** hasta esa fecha.
- **"Una previsión así se cumplió N de cada 10 veces"** quiere decir: se previó poca lluvia y llovió menos que lo normal. Sale de pronósticos viejos de verdad (`scripts/medir_evidencia.py`). Vale el número más bajo, y con menos de 8 de cada 10 no se escribe (`segura_desde`). Solo se dice con la NOAA o MET Noruega: con Open-Meteo no se midió.
- **Asunción, Clorinda y Formosa** no llevan "bajaría". Dicen si río arriba ya baja, cuánto sube ahí, la lluvia que se espera y lo que dice el INA. No se da el día en que empezaría a bajar. Si la cuenta viene diciendo de más, o acertó menos de la mitad de las veces a 7 días, `number_ok` es falso y se dice que la altura de la curva no es confiable después del tercer día.

- **Pegado a la curva van los renglones cortos** (`short`): título y texto, 100 letras o menos. Uno que no entra no se corta: queda solo en las pruebas. "El INA calcula parecido" se escribe si en todos los días la diferencia es de 20 cm o menos (`ina_parecido_cm`); si no, dice que calcula otra altura u otra cosa.
- **El Iguazú tiene dos flechas y se dice qué mide cada una:** en el mapa, la altura en Puerto Iguazú contra el día anterior; en la tabla, el agua que trae en Andresito contra el día anterior. Pueden ir para lados distintos.
- **El Iguazú se mira en Andresito**, el puesto más cercano al Paraná, y no en Salto Caxias, una represa de más arriba. Si en Salto Caxias volvió a subir, se dice al lado.
- En Formosa, Clorinda y Asunción el título es "¿Por qué sigue subiendo?" mientras suba. Que falta llegar agua que ya pasó por Concepción es "deducido, no medido", y solo se dice hasta 10 días después de que ahí empezó a bajar.

### "No pasaría de X m"
Campo `fall.peak.top8_m`, medido por `scripts/medir_tope.py` en `data/tope.json`. A la altura más alta de la curva se le suma lo que hizo falta para cumplirse **8 de cada 10 veces o más en las tres cosas a la vez**: en las temporadas no vistas, en los días con el Paraguay alto y en esta crecida. Es `null`, y no se muestra ningún tope ni puntitos, si no se llega, si hay menos de 8 temporadas, si el río está más alto que lo probado, si esta crecida todavía no lo pudo comprobar, o si habría que sumar más de `tope_maximo_cm`: un tope así asusta y no dice nada.

### Lo que dijimos y lo que pasó
Campo `track`, cuenta en `scripts/publicados.py`.
1. **Cada actualización guarda el pronóstico publicado** en `data/pronosticos_publicados.json`: un renglón por día (vale el último de ese día) y los últimos `guardar_dias` días. Lo guardado no se corrige nunca. Rehacer la cuenta sin red (`--offline`) no guarda nada.
2. **Se compara solo** con lo que después se midió, a 1, 3 y 7 días, y se ven todos los errores: el peor va en la frase. También si se cumplió cada "más bajo que hoy".
3. **Lo de días en que no se guardaba se llama siempre "rehecho después".** Es la cuenta de hoy puesta en un día pasado, con la lluvia que de verdad cayó, y ya aprendió de parte de esta crecida. No prueba cuánto habríamos acertado y nunca se suma con lo publicado.
4. Al lado va lo que había calculado el INA, con el mismo trato.
5. **En la ventana van en dos tablas separadas,** cada una con su título, y nunca se promedian juntas. Lo rehecho dice "Habría dicho", no "Dijimos". Si todavía no hay nada publicado para comparar, se dice desde qué día se guarda.

## 3. Cómo se escribe el "por qué"
Cada gráfica y cada tabla lleva un texto que explica por qué dice lo que dice. El programa lo arma con los datos del momento, en este orden, y **si falta un dato, esa frase no se escribe**:

1. **Qué hace el río hoy.** "Entre el 27 y el 28/12 subió 4 cm." Siempre con las fechas de las lecturas, nunca "desde ayer": la última puede ser de hace dos días.
2. **Por qué, un paso arriba.** "Por el Paraná viene menos agua: Yacyretá bajó de X a Y."
3. **Por qué, dos pasos arriba.** "El Paraguay crece porque en su cuenca media llovieron X mm desde el 1 de octubre; lo normal son Y."
4. **Qué viene.** Lluvia prevista para 7 días, contra lo normal.
5. **A qué velocidad.** "Entre tal y tal fecha bajaría unos X cm por día."
6. **Lo que puede pasar entre el día 17 y el 30.** Con poca lluvia, normal y mucha, y qué hicieron los otros El Niño fuertes.
7. **Para cuándo ya habría bajado:** solo la primera fecha con chance de 8 de cada 10 o más. Las menores no se escriben.
8. **Qué dice la historia.** Con El Niño y sin El Niño, con la cantidad de casos.
9. **Cuánto creerle.** Qué quiere decir el porcentaje, cuánto acertó en cada tramo y cuánto erró en esta crecida.

El resumen cambia según la situación. Se usa la primera que se cumpla:

| Situación | Cómo empieza |
|---|---|
| La cuenta da 3 cm más o más | "El río puede crecer unos X cm más, porque…" |
| Bajó 5 cm o más en 7 días (`texto_bajando_m`) | "El río ya está bajando: X cm en 7 días." y "Seguiría bajando porque…" |
| Está normal, a más de 1 m de evacuación | Si cambió menos de 5 cm en 7 días (`texto_bajando_m`): "El río está quieto y lejos de la marca de evacuación." Si subió más: "El río subió X cm en 7 días, pero está lejos de la marca de evacuación." No se habla de cuándo sale. |
| El resto | "El río está cerca de su punto más alto, porque…" y "Debería frenar porque…" |

- "Seguiría bajando" solo se escribe si el río ya está bajando. Si está quieto: "Podría bajar un poco". Si no: "Debería frenar".
- Después van los cm por día de cada tramo, con su principio y su fin: "entre tal y tal fecha bajaría unos X cm por día". El motivo de que baje más lento se dice **una sola vez**.
- El ritmo por día se dice solo dentro de los 16 días de pronóstico.
- Cierra con una de tres frases: "entre tal y tal fecha", si el rango entra en 30 días; "hacia tal fecha: entre tal y tal", con la chance a 30 días; o "en más de la mitad de los caminos que simulamos sigue sobre la marca hasta después de tal fecha".
- **No se llama bajada a un tramo que sube,** y la primera fecha del rango es la misma en la tarjeta y en la explicación.
- En los afluentes se cuenta qué hizo el río otras veces cuando llovió muy fuerte en los que más pesan (`impacto_afluente`), y se compara con la lluvia que se espera ahí: comparable (80 % o más), alcanza para frenar la bajada (40 % o más) o poca. La marca se midió en 5 días seguidos, así que se compara con los 5 días seguidos más lluviosos del pronóstico, no con los 7. Si el río ya sube, se dice "podría seguir subiendo", no "volver a subir".
- **Cuándo está en su punto más alto y cuándo empieza a bajar** se lee siempre de la curva dibujada: el punto más alto es el tramo de meseta (a 10 cm o menos del máximo) y la bajada empieza el primer día de color bajada. Las tarjetas y los textos usan esas mismas fechas. Si el INA espera la bajada para más tarde, se dan las dos fechas y se dice cuál es de quién.
- **La causa que se nombra tiene que ser un río que llega a esa ciudad.** A Itatí y a Posadas no les llega el Paraguay; a Formosa, Clorinda y Asunción no les llega el Paraná. Si no hay una causa medida, no se nombra ninguna.
- **La lluvia que ya cayó:** "todavía no se ve en el río" solo si tarda 5 días o más en llegar. Si tarda menos, una parte ya puede haber llegado.
- **El Niño:** los días sobre evacuación de un año pasado son la suma de seis meses, no una fecha para bajar de la marca. Se aclara al lado, porque la cuenta de la ciudad estima la primera vez que bajaría de esa marca.

Reglas de redacción:
- Castellano simple. Nada de "residuo", "percentil", "aforo" ni "datum".
- Todo número lleva unidad y con qué se compara.
- Un cálculo propio se dice como estimación. Nunca "va a bajar", sino "bajaría".
- Nunca se escribe una fecha exacta sin su rango: ni la del punto más alto, ni la del récord, ni la de bajar un metro. El récord se da desde el primer día en que la sombra lo toca; si el borde bajo no llega, se dice que puede no pasar.
- Si no hay datos para un rango honesto, no se da la fecha. Por eso una segunda subida se avisa sin día.
- El texto no reemplaza a Defensa Civil ni dice que ya pasó el peligro.
- **Todo "sube" o "baja" dice en cuánto tiempo.** De una represa se dice "suelta menos agua que el día anterior"; "que ayer", solo si la lectura es de hoy. Si suelta lo mismo que hace 7 días pero en 3 días cambió 3 % o más, se dicen las dos cosas.
- **Primero la lluvia que viene ahora, después lo que pasó otras veces,** aclarando "en otras crecidas, no en esta".
- **"Donde más llovió"** se refiere a las cuencas que le mandan agua a la ciudad. La lluvia de la ciudad va aparte, con sus milímetros.
- **Más o menos lluvia que lo normal:** los límites son siempre los de `lluvia_comparada`, en los textos y en la tabla de afluentes.
- **Posadas:** cuánto se movió el lago sale de las lecturas del último mes, con el mínimo y el máximo, y se compara con su altura habitual. No se dice "altura de siempre" ni se da un movimiento fijo.
- **Dos mediciones del mismo río** llevan el lugar de cada una. El Iguazú se mide en la represa Salto Caxias (ONS) y en Andresito (INA); la flecha que va al lado de un caudal es la del caudal, no la de la altura del puerto (cambio de 3 % o más en un día).
- **Metros de ciudades distintas:** donde se ven juntos, se aclara que cada ciudad mide desde su propio cero.
- **Si los datos de un río contradicen la idea general sobre El Niño,** se dice con los números y se aclara que no sabemos por qué.
- **Días sobre evacuación de otros años:** los 180 días siguientes, sin contar el de partida.
- **Si el INA y nuestra cuenta no bajan el mismo día,** se dice que son dos cálculos distintos.
- **"Sobre la marca de evacuación"** va entero en los carteles y en la leyenda. Solo en las etiquetas del mapa se acorta a "Sobre evacuación", porque el texto entero pisa el dibujo.
- **En la leyenda de la curva:** rombo, lo que calcula el INA; zona gris, el río puede andar por ahí.

Lo que se ve primero (pedido del dueño, 29/12/2026; vale para celular y computadora):
- **Arriba, siempre a la vista,** la casita y el título. El título dice qué hace la página. Hoy es provisorio, falta que elija el dueño: se cambia en `web/index.html`, está en tres lugares seguidos y una prueba avisa si no coinciden. Debajo va qué se encuentra en la página; en celular, solo la primera oración.
- **La casita** lleva al principio: cierra lo que esté abierto, sube arriba de todo y deja la ciudad elegida. Está también en todas las ventanas, porque la gente se perdía.
- **El orden, y nada más:** altura, mapa del río, curva, "Lo que viene de río arriba" y lluvia de 3 días. Con la curva van, en este orden: el aviso si la altura no es confiable, el porqué y los recuadros. En computadora van a la izquierda la altura, el mapa y la lluvia; a la derecha, la curva y lo que viene.
- **El cuadro de la altura es corto:** a la vista van solo la altura con el día en que se midió ("Altura medida el 29/12"), la flecha y los cm por día. Si el dato es viejo, "Dato viejo", chiquito. Con la flechita se abre lo demás: cuánto está sobre la marca, el récord, las alcantarillas, el día de la medición, a quién llamar y que la página no ordena evacuar. No hay botones de "Llamar" ni de "Qué hacer".
- **Lo poco seguro no se muestra.** Una fecha estimada, una frase o un "más bajo que hoy" va a la vista, y en el resumen, solo si se cumplió 8 de cada 10 veces o más (`segura_desde`). Si no llega, no se escribe: ni siquiera con "poco segura".
- **Cuánto creerle se dice de una sola forma:** "Qué tan seguro: 8 de 10", con diez puntitos. Menos de 8 no se muestra, ni el número ni los puntitos.
- **"Punto más alto"** lleva las fechas y "Unos X m". "No pasaría de X m" y los puntitos van solo si está medido (`fall.peak.top8_m`).
- **Los recuadros debajo de la curva,** en este orden y solo los que cumplen: "Punto más alto", "En 10 días: más bajo que hoy" (ver "Las dos cuentas"), "Sobre los 7 m: por lo menos hasta el…", "Baja 1 metro" y "Baja de los 7 m". Cada uno dice una sola cosa, en pocas palabras. Las fechas van completas, con el año: "28-12-2026 → 03-01-2027". Una fecha estimada lleva siempre su rango.
- **Un solo "Ojo", el más claro.** Si la altura de la curva no es confiable (`number_ok` falso: hoy Formosa, Clorinda y Asunción), va eso, no sale "Punto más alto" y del récord no se da el día. Si no, el aviso de que la cuenta viene diciendo de más. Si no se pudo medir hasta dónde llega el río, eso. Nunca dos juntos. El dibujo de la curva no se toca.
- **Lo que viene de río arriba es una sola tabla,** con todos los ríos y las represas que llegan a esa ciudad, de más a menos agua (m³/s).
  - Rojo y "más": manda más agua. Verde y "menos": se está normalizando. Gris: igual o sin dato. El color va siempre con una flecha y una palabra.
  - Cada fila dice contra cuándo se compara: las represas y los puertos, contra el día anterior ("en 1 día"); los afluentes de Brasil, contra una semana antes ("en 7 días").
  - Los que no tienen caudal medido van al final, ordenados por cuánto llovió en 30 días contra lo normal. Nunca se les pone un caudal inventado. Una línea de la tabla lo dice.
  - El Iguazú va una sola vez, con lo que se mide en Andresito. Si falta, con Salto Caxias. Si en un día va para un lado y en la semana para el otro, se dicen los dos: "más, en 1 día" y "menos que hace 7 días". Lo mismo en las pruebas.
  - "Viejo (27/12)": el último dato que publicaron, con su fecha.
- **El reparto del agua** va arriba de esa tabla, solo en Corrientes y corto: cuánta pasa, cuánta viene del Paraná y cuánta del Paraguay, con su "más o menos". El Paraguay lleva en la tabla el mismo número que en el reparto. Un dato dudoso se dice a la vista y en su fila.
- **La "i" de cada parte** (mapa, curva, lo que viene, lluvia) abre de dónde sale el dato y, más abajo, la explicación larga. Empieza siempre con una frase corta, lo más importante. Es una sola por parte: no se llena la página de íconos ni de botones. En la altura, la flechita cumple esa función.
- **Al pie, en una línea chica:** cuándo se actualizó la página y que no reemplaza las alertas oficiales. Abajo, "Hecha por Marcos Roig" con su LinkedIn: la dirección se pone en `LINKEDIN`, en `web/app.js`. Mientras esté vacía, el renglón no aparece.
- **Los cm por día** son el promedio de los últimos `dias_promedio` días medidos (hoy, 3): la diferencia entre la última altura y la de 3 días antes, dividida por esos días y redondeada. Lo pidió el dueño. **El mapa usa el mismo número en las ciudades,** así no se contradicen. En las represas y en Puerto Iguazú, el mapa muestra el cambio del último día. Que es un promedio se dice al abrir la flechita. Si da 0, "casi quieto". Si faltan lecturas, se dice.
- **Las dos barras punteadas de la curva** encierran el punto más alto. La primera: "Dejaría de subir: 7/1" (`fall.peak.from`). La segunda va en el primer día que la curva pinta como bajada (`fall.peak.falls`), pero **no escribe el día**: no hay un rango medido. Dice la parte del mes: "Empezaría a bajar: principios de enero" (1 al 10), "mediados" (11 al 20) o "fines". Son las mismas fechas de "Punto más alto".
  - No se marca "un metro menos, como pronto": es la fecha más optimista y se leía como promesa. Tampoco dónde termina la bajada: en varias ciudades sigue hasta el final de la curva.
  - Si una fecha no existe o no entra en la curva, esa barra no se dibuja. Nunca se inventa. Si el río ya está bajando, va una sola, en la última altura medida, y dice "Ya está bajando".
  - Posadas no lleva barras: la altura la maneja la represa.
- **Lluvia prevista en 3 días** (`lluvia_3_dias_mm`): "poca" si son menos de 15 mm, "media" de 15 a 49 y "fuerte" desde 50. Va en dos partes. Primero **río arriba**, la que sí hace subir el río y tarda días: verde, naranja y rojo oscuro. Después **las ciudades**, que casi no sube el río pero puede inundar calles: tonos de azul, para que no parezca una alarma del río. Nunca se escribe "algo": no se entiende. Es una ayuda para leer los milímetros, no una alerta.
- **"Río arriba" es distinto en cada ciudad:** van solo las zonas cuya lluvia le llega, las mismas que usa la cuenta (`lag_by_city`). En Formosa, Clorinda y Asunción, el Paraguay; en Posadas e Itatí, el Paraguay no.
- **Afluentes:** "más", "menos" o "igual" es lo mismo que "crece", "afloja" o "igual" de la explicación.
- **En celular la curva muestra** los últimos `dias_curva_celular` días medidos, la marca de evacuación y el máximo. Los rombos del INA y el mes entero están en la "i" de la curva. El promedio y la altura habitual, en celular y en computadora, también.

Seguridad y claridad para el vecino:
- **Qué hacer y a quién llamar va adentro de la flechita del cuadro de la altura,** y arriba de todo mientras no hay datos: "Esta página no ordena evacuar. Si Defensa Civil te avisa o ves que el agua se acerca, salí. En Argentina: 103." El teléfono se puede tocar para llamar y cambia con la ciudad (`emergencias`). Que la página no reemplaza a los organismos oficiales se dice siempre, al pie.
- **De dónde salen los teléfonos** (revisados el 29/12/2026). Un teléfono solo se cambia o se agrega con una fuente oficial:
  - Argentina, 103, Defensa Civil: [ENACOM, números especiales](https://www.enacom.gob.ar/numeros-especiales_p811), [Corrientes](https://seguridad.corrientes.gob.ar/home/direccion-de-defensa-civil), [Formosa](https://www.formosa.gob.ar/defensacivil) y [Misiones](http://www.proteccioncivil.misiones.gob.ar/index.php/telefonos-para-emergencias/).
  - Paraguay, 911, número único de emergencias en todo el país: [Ley 4739](https://www.bacn.gov.py/leyes-paraguayas/3143/crea-el-sistema-911-de-atencion-despacho-y-seguimiento-de-comunicaciones-de-emergencias).
- **Nunca "sale de evacuación":** parece una orden. Se dice "baja de la marca de evacuación", y en el recuadro va corto, con la altura de esa ciudad: "Baja de los 7 m".
- **De dónde sale cada dato, en palabras del vecino:** "Medido", "Modelos de lluvia", "Cálculo nuestro", "Dicho por el INA" (o el organismo que corresponda) y "Dicho por la prensa". "API" solo aparece en la pestaña Técnico, como nombre del índice de humedad previa, y ahí se explica.
- **Desagües:** "Puede salir agua por las alcantarillas", no "reflujo".
- **La hora en que se midió va en el cuadro de la altura, al abrir la flechita:** "Medido el 28/12 a las 0 h; ahora puede estar distinto." El día se ve sin abrir nada.
  - **La hora va solo donde está comprobada** (`HORA_COMPROBADA` en `scripts/fuentes.py`): Corrientes, Itatí y Clorinda, 0 h. En Formosa, Paso de la Patria, Posadas y Asunción va solo el día: "Medido el 30/12". El INA les pone 0 h a todas, pero en Formosa no es cierto. Una hora nunca se inventa.
  - **En Formosa se aclara:** "Otra lectura de Prefectura del mismo día puede dar unos 7 cm menos, y no sabemos cuál es la buena." No se restan los 7 cm ni se cambia de serie: la historia está hecha con esta. Prueba en `docs/METODO.md`, "Los 7 cm de Formosa".
- **La altura de hoy no espera a GitHub.** GitHub saltea corridas o las deja en la fila, y el INA ya tiene la altura nueva. Por eso la página se la pide directo al INA al abrirse:
    - **Un solo pedido** por todas las ciudades. Después espera `altura_directa.cada_min` minutos, o `si_falla_min` si falló. No pide con la pestaña tapada ni si ya tiene la de hoy. No manda ningún dato del vecino.
    - **Entra solo una lectura creíble:** de la serie correcta, dentro de los límites de `scripts/fuentes.py`, más nueva que la que había, que no sea del futuro y sin un salto de más de `salto_imposible_m` por día. Las series y los límites se cambian en un solo lugar: `INA_ESTACIONES`.
    - **Si el INA no contesta en `espera_s` segundos,** falla o manda algo raro, queda la altura que ya estaba, con su fecha. No se muestra ningún error.
    - **La altura nueva va en todo lo que dice cómo está el río:** el cuadro, los cm por día, la marca, el récord y el mapa. **La curva, las fechas y las chances no se tocan:** son de la última cuenta, y arriba de la curva dice con qué altura se hizo y cuál todavía no entró. Si el río está fuera de lo que esa cuenta esperaba, también lo dice.
    - Lo que la altura nueva ya desmintió no se muestra. Ejemplo: "No pasaría de 8,47 m" con el río en 8,50.
    - **Asunción** no se pide así: el sitio de Paraguay no lo permite. Queda la de la última corrida.
- **Página atrasada.** Si la última actualización tiene más de `atraso_horas` horas, se dice arriba de todo, en una frase.
- **"Hoy" y "ahora" vencen.** Si ya es otro día, o si hay una altura más nueva que la de la cuenta, en lo que calculamos se cambian por la fecha: "más bajo que el 29/12". La lluvia prevista dice siempre de qué días es, y avisa si esos días ya pasaron. Una fecha que ya pasó no va en los recuadros. Un reporte del INA de más de `reporte_viejo_horas` horas se da por viejo aunque no haya corrido nada.
- **Las corridas en GitHub:** nunca dos a la vez sobre los mismos datos. Cada una tiene un límite de tiempo, para que una colgada no frene a las demás. Las pruebas corren solo al subir código. Una lanzada a mano saca a la que está trabada.
- **Cuándo se actualizó la página** va al pie: no es lo mismo que cuándo se midió.
- **Al lado de cuándo se midió** va cuánto cambió entre las dos últimas lecturas, con sus fechas: "Subió 4 cm, del 27 al 28/12".
- **Las alturas de los puertos argentinos son las de Prefectura Naval,** que publica el INA el mismo día. Si esa lista no responde, va la media diaria del INA, que es la misma lectura pero llega un día después.
- **Si la cuenta viene diciendo de más, se avisa.** Cada vez se repasa qué habría dicho hace 7, 8 y 9 días, con la lluvia que de verdad cayó. En Formosa, Clorinda y Asunción, si las tres veces dijo de más, en promedio `aviso_de_mas.cm` cm o más, **y** en Concepción el río ya bajó `baja_arriba_cm` cm o más desde su máximo de la semana y sigue bajando, sale la frase "Ojo: esta cuenta puede decir de más". Se va sola cuando deja de cumplirse. No cambia la curva.
- **Ningún dato que cambia se carga a mano.** Todo se busca solo cada 3 horas, también lo que dice el INA y la altura de Asunción. Si una fuente falla, queda el último dato con su fecha.
- **"El INA espera que…" sale del reporte diario del INA** (`scripts/reporte_ina.py`), con reglas fijas:
    - Usa solo las frases sobre los próximos días y solo las del tramo de esa ciudad.
    - Reconoce si sube, baja, está cerca del pico o quieto, por cuántos días, y si sigue sobre evacuación.
    - Si una frase no se entiende con seguridad (dice "no", o sube y baja a la vez), se cita entre comillas. Nunca se interpreta.
    - La fecha del pico oficial sale solo si el reporte la dice, o si dice "cerca del pico durante N días y después baja".
    - Lleva la fecha y el enlace al reporte. A los 4 días sin uno nuevo, se avisa que es viejo. No cambia nuestra cuenta.
- **La página abierta se renueva sola** si cambió el diseño. Espera a que nadie la esté usando: pestaña tapada, o 5 minutos quieta y sin ventanas abiertas. Vuelve a la misma ciudad y al mismo lugar. Se renueva una sola vez por versión, para que nunca quede recargando.
- **Las pruebas nunca leen los datos del día.** Usan datos guardados en `tests/`. Si no, un dato nuevo frenaría la página.
- **El récord se avisa adentro del cuadro de la altura,** en la "i" de la curva y en el mapa. Si ya se superó, se dice. Si nuestra cuenta lo pasa, va en condicional y con su rango: "podría pasar el récord". Si el dato es de la prensa, se dice "según la prensa".
- **La etiqueta de cada altura sale del origen de ese dato,** en la curva, su leyenda y su tabla: "Medido (INA)" o "Medido (DMH Paraguay)". Nunca se escribe fija.
- **La tabla de números de la curva** va en orden de fecha. Los días que calcula el INA llevan también nuestro cálculo, y cada fila dice de quién es.
- **Si no se puede calcular cuánto subiría,** se dice qué nos falta saber: "cuánta agua pasa por Formosa con cada altura del río", no "falta la curva altura-caudal".
- **Si no hay datos,** el mensaje es para el vecino: qué hacer y a quién llamar. Nada de programación.
- **"Dato viejo" quiere decir que falta uno que ya tendría que estar.** Se cuenta desde el comienzo del día medido:
  - una altura, a las `dato_viejo_horas`: la del día siguiente sale antes del mediodía;
  - un caudal, a las `caudal_viejo_horas`: sale un día después, hacia las 14:15, y a las 17:30 ya están todos. Hasta ahí es lo más nuevo que hay, y va solo la fecha: "del 28/12".
- **Un dato viejo** dice "Dato viejo", con su fecha, también en el mapa; en el del celular, "Viejo", para no pisar otro nombre. En la tabla de lo que viene dice de qué día es ("del 27/12"), y "viejo" solo si tiene más de 3 días. Ningún otro texto lo tapa.
- **Si falla una fuente que entra en la cuenta,** se avisa arriba cuál es y de qué fecha es el dato que se usa. Las noticias, el pronóstico oficial del INA y la altura de Puerto Iguazú se muestran pero no entran en ninguna cuenta: si fallan, se dice solo en la "i" de la curva.
- **En cada lista de fuentes** van solo las de esa parte que se usan en ese momento.

## 4. Configuración (la lee el programa)
```json
{
  "el_nino": {"umbral_oni": 0.5, "fuerte_oni": 1.4},
  "modelo": {
    "corrientes": {"propio": "corrientes", "puertos": ["itaibate", "itati", "paso_patria", "iguazu"], "niveles": ["clorinda", "iguazu"], "frenado": "clorinda", "lluvia": ["paraguay_medio", "parana_medio", "parana_alto"], "evac_m": 7.0},
    "paso_patria": {"propio": "paso_patria", "puertos": ["itaibate", "itati", "iguazu", "corrientes"], "niveles": ["clorinda", "iguazu"], "frenado": "clorinda", "lluvia": ["paraguay_medio", "parana_medio", "parana_alto"], "evac_m": 7.0},
    "itati": {"propio": "itati", "puertos": ["itaibate", "paso_patria", "iguazu", "corrientes"], "niveles": ["clorinda", "iguazu"], "frenado": "clorinda", "lluvia": ["parana_medio", "parana_alto"], "evac_m": 7.5, "caudales": [5, 7, 10, 14]},
    "clorinda": {"propio": "clorinda", "puertos": ["corrientes"], "niveles": ["corrientes"], "paraguay": ["concepcion", "asuncion", "rosario"], "lluvia": ["paraguay_arriba", "pantanal"], "evac_m": 6.0, "aprende_rio_alto_m": 1.5},
    "formosa": {"propio": "formosa", "puertos": ["clorinda", "corrientes"], "niveles": ["clorinda"], "paraguay": ["concepcion", "asuncion", "rosario"], "lluvia": ["paraguay_arriba", "pantanal"], "evac_m": 8.3}
  },
  "certeza": {"tope_maximo_cm": 50, "objetivo": 0.8, "punto_mas_alto": 0.8, "temporadas_minimas": 8, "temporadas_para_mostrar": 5, "dias_minimos_esta_crecida": 5, "esta_crecida_hasta_dia": 14, "redondeo_pct": 5, "dias_de_la_chance": [7, 14, 21, 30, 45, 60, 75, 90, 120], "fechas_de_la_chance": [16, 30, 60, 90], "bordes_del_rango": [0.1, 0.9], "desvio_maximo_de_la_chance_pct": 15, "maximo_pct": 95},
  "acuerdo": {"dias": 10, "baja_cm": 5, "dato_maximo_dias": 3},
  "evidencia": {"lluvia_minima_mm": 15, "itaipu_desde_m3s": 18000, "itaipu_baja_pct": 10, "cambio_pct": 10, "cambio_represa_pct": 3, "renglon_letras": 100, "ina_parecido_cm": 20, "agua_en_camino_dias": 10},
  "razones": {"causa_minima_pct": 60, "lluvia_de_a_mm": 5, "aporte_minimo_pct": 5, "temporadas_minimas": 3, "lluvia_arriba_itaipu_dias": 6, "diferencia_maxima": 10},
  "publicado": {"guardar_dias": 60, "a_dias": [1, 3, 7], "rehechos": 10, "filas": 20},
  "frase": {"dias_minimos": 7, "alturas_a_dias": 7, "segura_desde": 8},
  "fecha_estimada": {"hasta_dia": 120, "miembros_por_temporada": 8, "dias_del_error": [3, 7, 14, 21, 30, 45, 60, 90, 120], "temporadas_nino_fuerte": 3},
  "dias_de_la_cuenta": [1, 2, 3, 5, 7, 10, 14, 16, 21, 30, 45, 60, 75, 90, 120],
  "suavizar_dias": [21, 30],
  "atraso_caudales_dias": 2,
  "probado_desde_m_bajo_evacuacion": 3,
  "historia_corregida": false,
  "hueco_maximo_dias": 4,
  "salto_imposible_m": {"iguazu": 10, "otros": 1.5},
  "tope_dato_raro": 3,
  "atraso_maximo_dias": 2,
  "lluvia_faltante_dias": 3,
  "lluvia_que_no_coincide_mm": 100,
  "cambio_de_fase_m": 0.05,
  "impacto_afluente": {"minimo_pct": 70, "cuantos": 3},
  "texto_bajando_m": 0.05,
  "lluvia_comparada": {"muchisima": 1.5, "mucha": 1.15, "poca": 0.85},
  "aporte_afluente": {"dias_recientes": 10, "dias_previos": 20, "crece": 1.25, "afloja": 0.75, "cambio_caudal": 0.1},
  "rango_ancho_dias": 21,
  "pronostico_dias": 16,
  "horizonte_maximo_dias": 30,
  "casi_no_baja_m": 0.5,
  "vista": {"dias_promedio": 3, "dias_curva_celular": 21, "atraso_horas": 6, "reporte_viejo_horas": 96, "lluvia_3_dias_mm": {"algo": 15, "mucha": 50}},
  "pasado_diario": {"firme_dias": 15, "lluvia_firme_dias": 100, "lluvia_maxima_mm": 300, "quieto_dias": 4, "quieto_vecino_m": 0.15, "copia_dias": 6, "copia_movido_m": 0.3,
    "salto_dia_m": {"corrientes": 0.6, "clorinda": 0.5, "formosa": 0.7, "itati": 1.1, "paso_patria": 0.7, "itaibate": 1.2, "iguazu": 7, "posadas": 0.7, "asuncion": 0.45, "concepcion": 0.6, "rosario": 0.55},
    "contra_vecinos_m": {"corrientes": 0.35, "clorinda": 0.25, "formosa": 0.56, "itati": 0.48, "paso_patria": 0.31, "itaibate": 0.98, "asuncion": 0.28, "concepcion": 0.31, "rosario": 0.34},
    "vecinos": {"corrientes": ["paso_patria", "itati"], "paso_patria": ["corrientes", "itati"], "itati": ["paso_patria", "itaibate"], "itaibate": ["itati", "paso_patria"], "clorinda": ["asuncion", "formosa"], "formosa": ["clorinda", "asuncion"], "asuncion": ["clorinda", "rosario"], "concepcion": ["rosario"], "rosario": ["concepcion", "asuncion"]},
    "caudal_veces": {"itaipu": 1.3, "itaipu_in": 1.35, "porto_primavera": 1.55, "yacyreta_out": 1.45, "paranaiba": 2.35, "paranapanema": 2.8, "iguazu": 4.6, "tiete": 4.1, "ivai": 3.3, "piquiri": 4.5, "amambai": 2.3, "iguatemi": 1.85, "ivinhema": 1.5}},
  "altura_directa": {"cada_min": 30, "si_falla_min": 10, "espera_s": 12},
  "temporada_desde": "10-01",
  "dato_viejo_horas": 36, "caudal_viejo_horas": 66,
  "aviso_de_mas": {"cm": 20, "baja_arriba_cm": 10},
  "respaldo": {"dias_minimos": 5, "diferencia_pct": 10, "diferencia_m": 0.1},
  "emergencias": {"Argentina": {"telefono": "103", "avisa": "Defensa Civil"}, "Paraguay": {"telefono": "911", "avisa": "la Secretaría de Emergencia Nacional (SEN)"}},
  "nombres_grupos": {
    "paraguay_medio": "la cuenca media del Paraguay (Apa, Jejuí, Manduvirá, Tebicuary y Chaco)",
    "paraguay_arriba": "la cuenca media del Paraguay (Apa, Jejuí, Manduvirá y Chaco)",
    "pantanal": "el Pantanal", "andes": "el Pilcomayo y el Bermejo",
    "parana_medio": "la cuenca media del Paraná (Iguazú, Ivaí, Paranapanema y Misiones)",
    "parana_alto": "el alto Paraná en Brasil"
  }
}
```

## 5. Límites que hay que decir siempre
- La lluvia prevista acierta bien 3 días, regular hasta el 7, poco hasta el 11 y casi nada desde el 12. Después del día 16 no hay pronóstico: por eso se dan tres casos.
- En el verano de 1982/83, con El Niño fuerte, Corrientes tardó más de cinco meses en bajar de 7 m. Probada en esos días, la cuenta de hoy también queda baja: a 30 días acertó 5 de cada 10 veces.
- En esta crecida el Paraguay subió más de lo que da la cuenta: a 7 días acertó 4 de cada 10 veces en Clorinda y 1 de cada 10 en Formosa. Por eso ahí no hay porcentaje para las fechas.
- Las crecidas grandes medidas son pocas: el porcentaje puede estar corrido unos 10 puntos.
- **En los El Niño fuertes las fechas fallan más.** Son 3 crecidas completas (1983, 1998 y 2016): en el Paraná el rango acertó 5 o 6 de cada 10 veces, y cuando falló el río casi siempre bajó más tarde.
- Las superficies de los afluentes son aproximadas y falta la revisión de un hidrólogo.
- La lluvia registrada (NASA POWER) y la pronosticada son estimaciones de modelos corregidos con mediciones, no pluviómetros ni "satélite" a secas. Contra los pluviómetros de Paraguay, la de un mes difiere 22 % en promedio, a veces de más y a veces de menos (`data/calidad_datos.json`). Ya no se dice que marca 15 % de menos: no se sostiene.

## 6. Para cambiar algo
Editar este archivo y correr `python -m pytest`. Si se toca el cálculo, además:
1. `python scripts/calibrar_lluvia.py`, que vuelve a ajustar las cuentas.
2. `python scripts/medir_certeza.py`, que vuelve a medir errores, porcentajes y chances.
3. `python scripts/medir_fechas.py`, que vuelve a medir las fechas estimadas (Brier) y guarda los errores con que se simula.
4. `python scripts/medir_contraprueba.py`, que vuelve a medir el reparto del agua y los datos dudosos.
5. `python scripts/medir_alto_parana.py`, que vuelve a medir el Alto Paraná.
6. `python scripts/medir_frase.py`, que vuelve a medir la frase de cada ciudad. Después, `medir_acuerdo.py`, `medir_evidencia.py` y `medir_tope.py`.
7. `python scripts/medir_lluvia.py` y `python scripts/medir_servicio_altura.py`, si cambian las zonas, los cortes o los servicios de lluvia.
8. `python scripts/comparar_cuentas.py`, que compara la cuenta con sus variantes.

Si el error no baja de forma pareja, el cambio no se pone, y se anota en [docs/METODO.md](docs/METODO.md) que no sirvió. Si es un empate, queda lo más simple.

## Marcas de cada puerto y quién publica cada dato

- Las marcas de alerta y evacuación y el cero de la escala son los que publica el INA para cada puerto, y se leen solos. Posadas también tiene: alerta 11 m y evacuación 12 m.
- Lo que entra a Yacyretá, cuando sale del sitio de la represa, es lo que la represa **esperaba** que entrara. Se cita a la represa y se dice, no se atribuye al INA.
- El INA publica los caudales del día a medianoche. Por eso, un caudal "de ayer" puede cambiar de rumbo en la primera actualización del día.

## Si la cuenta no es confiable en una ciudad

- Si en esta crecida la cuenta se viene pasando (hoy: Formosa, Clorinda y Asunción), la página **no da la fecha** en que dejaría de subir o empezaría a bajar, **ni cuánto falta**. Dice "No sabemos". Las dos barras punteadas no se dibujan.
- Cuando la cuenta vuelve a acertar, todo eso reaparece solo.
- Si la fecha en que dejaría de subir es el último día medido, la barra dice "Casi no subiría más", no una fecha pasada.
- Si un río trae menos agua que hace una semana pero el último día volvió a subir mucho, se dicen las dos cosas.
- "Las pruebas" empiezan por lo que ya se midió. Cuánto le erramos va después.

## Cómo llegamos a esta conclusión

Lo que tiene que cumplir la sección desplegable. Pedido de Marcos del 30/12.
- **El % final es el promedio de los cálculos.** Lo decidió Marcos: se suman los % que se ven y se divide por la cantidad, para abajo. La versión anterior mostraba otra cuenta y decía "no es un promedio": era un error nuestro.
- **Un % solo no explica nada.** Marcos: "¿95 % de qué? ¿Quién sabe cómo llegamos a ese 95 %?". Cada causa dice, a la vista y sin tocar nada, tres cosas: qué pasó (con el número de hoy y el de antes), qué calculamos, y **"Por qué 95 %"**: cuántos días parecidos buscamos, de cuántos años, y en cuántos de cada 100 se cumplió.
- **Clara, sin "un mundo de datos inútiles".** A la vista va solo lo que contesta "¿por qué?" y "¿cómo lo sabés?". Lo que es para especialistas, detrás de un solo botón: "Ver los números".
- **Lluvia caída no es agua que llega segura.** Que llovió es un hecho; cuánta llega depende del suelo y de lo que guarden las represas. La registrada sale con días de atraso: los últimos días se dicen como estimados.
- **El caudal ya medido río arriba es lo más firme que tenemos.** Esa agua ya pasó y viene en camino: va en el renglón de cada represa, con cuánto soltó, cuánto soltaba una semana antes y cuánto tarda en llegar. No es exacto: el error medido es de hasta 8 % en Itaipú, 9 % en Yacyretá y 15 % en el Iguazú (`data/calidad_datos.json`). El margen va en "Ver los números".
- **El promedio se comprueba con el pasado.** Aparte se mide cuántas veces pasó lo mismo en situaciones parecidas (`total_pct`), en temporadas que la cuenta no vio. Se ve debajo del promedio, con la suma escrita: (95 + 88 + 92) ÷ 3 = 91. Si se aparta más de `diferencia_maxima` puntos del promedio, se agrega "Los dos números no coinciden: tomalo con cuidado". En Formosa, Clorinda y Asunción esa medición ya es una de las causas: no sirve de comprobación aparte y no se dice.
- **Qué entra en el promedio:** solo lo que tiene % medido. Con un solo cálculo no se escribe "promedio": vale lo medido. Lo que juega en contra nunca suma como si ayudara: de la lluvia de más se promedia el tope ("no más de 70 mm"), no la probabilidad de que llueva más.
- **Entre varios resultados se muestra el más bajo.** Si esta crecida da peor que las otras, vale esta. Las pocas temporadas se dicen.
- **No se elige el corte que da mejor.** La condición se fija por una razón del río antes de mirar, y se anota cuántas se probaron. También se dice cuánto pasa sin la condición.
- **Una causa tiene que llegar a tiempo.** Si su agua llega después de la fecha de la conclusión, no la explica: se dice que influye más tarde.
- **Siempre se muestra lo que va en contra** (hoy: el Paraguay creciendo y la lluvia en el Iguazú y Misiones).
- **Acá sí se ven causas con menos de 8 de 10.** Solo acá: en el resto de la página sigue la regla de 8 de 10.
- **"No llovería más de X mm"** lleva el % que de verdad se cumplió, no el buscado. Si falta un servicio o se prevé más de lo probado, la frase no aparece.
- **Una frase que cambia por pocos centímetros no se afirma.** "Si llueve el doble, igual bajaría" pasó a "ya no bajaría" de un día para otro: si el margen cruza el cero, se dice que no se sabe.
- **Si dos cuentas nuestras no coinciden, se dicen las dos,** nunca solo la más baja: el que vive cerca del río tiene que prepararse para la más alta. Pasó en Formosa: las crecidas parecidas daban hasta 46 cm más en 7 días y la curva, 80.
- **Un mismo dato, un solo valor.** Misma fuente, mismas fechas y mismo plazo en toda la página. "Menos" o "más" dice contra cuándo: contra ayer o contra hace 7 días.
- **Lo que no se mide se dice.** Del Pilcomayo y el Bermejo no hay caudal al día, pero el INA publica su altura (series 37849 y 26506): el caudal se deduce de ella con `data/bermejo_pilcomayo.json` y lleva "deducido, no medido". "Poca agua" es menos que lo común en esa época. Si la altura falta, es vieja o se sale de lo medido, se vuelve a decir que no sabemos cuánta traen. No entran en la cuenta de la altura. **Ojo:** las series 35887 y 35888 ("Puerto Bermejo" y "Puerto Pilcomayo") son caudales del Paraguay.

### Las causas de ríos
Lo medido está en `data/razones.json` (`scripts/medir_razones.py`); se aplica cada día con `scripts/razones_rios.py`.
1. **Cómo se sabe si llega a tiempo:** se compara el agua que está llegando hoy a Corrientes con la que estaría llegando dentro de 10 días, con los días de viaje medidos. Lo que Yacyretá suelte después no explica esa fecha.
2. **La condición es una sola:** el río en crecida (Yacyretá 20.000 m³/s, Itaipú 18.000, Iguazú 4.000) y nuestra cuenta diciendo 10 % menos o más. Son los cortes que ya usaba la página. Si no se cumple, no se afirma ni se promedia: va en "Lo que no sabemos", en "Ver los números".
3. **Paraguay:** la ciudad subió 20 cm o más en 7 días y Concepción ya bajó 10 cm desde su máximo: subiría menos que la semana pasada. No quiere decir que baje.
4. **El más bajo** es entre las otras temporadas (por día y por temporada) y esta crecida, si tiene `dias_minimos_esta_crecida` días o más. Nunca más de `maximo_pct` %.
5. **Cuándo dejaría de subir** (Clorinda, Asunción y Formosa): se cuenta desde el máximo de Concepción (`stop_rising` en `data/razones.json`). Solo si Concepción llegó a 5,5 m, ya bajó 10 cm hace 7 días o menos, y la ciudad todavía sube. Se dice entre qué fechas y "al menos por un tiempo": 1 de cada 5 veces volvió a subir después. Dice cuándo, nunca hasta qué altura. Es uno de los cálculos del promedio, salvo con menos de 8 temporadas (Formosa): ahí van los casos, sin %. En Formosa, hasta 2005 se usa Alberdi, que está enfrente: sin esas crecidas el rango salía demasiado angosto. **Si Concepción está más alta que en todos los casos medidos, va solo en el desplegable y se dice.**
6. **"Probamos con la lluvia de 45 veranos"** (`scripts/medir_simulador.py`) mide solo cuánto depende de la lluvia. No es una probabilidad ni un margen: el error de la cuenta no está ahí. No reemplaza al rango de la curva: se probó y no ganó.
7. **Itatí puede bajar mucho más que Corrientes:** el Paraguay alto sostiene a Corrientes y a Itatí no. No es un error.

### "No llovería más de X mm"
- Sale de `data/razones_lluvia.json` (`scripts/medir_razones_lluvia.py`): los mm previstos a 7 días, promedio de la NOAA y MET Noruega, por `times` más `plus_mm`, para arriba de 5 en 5. Se usa el X para 90 y se dice **lo que de verdad se cumplió**: el más bajo entre las otras temporadas y esta crecida.
- **Al cambiar el día se vuelve a pedir la lluvia prevista,** aunque haya pasado poco: lo guardado de ayer no llega al séptimo día y la causa desaparecía de noche.
- Sin uno de los dos servicios, o con más mm previstos que todo lo probado, no se dice.
- **Si se prevé 1,15 veces lo normal o más, va en contra** y el renglón lo dice, con la flecha roja. Si no hay un tope medido, dice "más que lo normal", sin %.

### Cómo se muestra
Campo `fall.evidence.reasons`, cuenta en `scripts/razones.py`. Marcos pidió calidad y claridad, no cantidad.
1. **Cerrada** se ve la conclusión y su probabilidad. **Abierta**, en este orden: las causas, el promedio, margen de error, qué puede fallar y los datos.
2. **Cada causa:** un título corto con su %; abajo, qué pasó y qué calculamos; y "Por qué X %". En palabras de todos: "años" y no "temporadas", "de cada 100" y no "probabilidad condicional". El número del texto es siempre el mismo que se muestra: si vale esta crecida porque dio más bajo, se dice.
3. **Lo que ya pasó y va en contra se ve siempre,** en un renglón sin %, salvo que otro renglón ya lo diga.
4. **Los ríos que llegan a Itaipú se suman todos.** Mostrar solo el que más baja sería elegir. Un cambio de menos de `cambio_pct` % dice "casi lo mismo". Todos contra 7 días antes; si el último día volvió a subir, se dice.
5. **La lluvia ya caída no se rellena:** si falta un día, el renglón no aparece. El día que todavía no terminó no cuenta. Los días que la NASA no publicó dicen "estimada, no medida".
6. **La lluvia de río arriba de Itaipú tarda `lluvia_arriba_itaipu_dias` días o más.** No sirve el "1 a 8 días" del Alto Paraná: ese se midió con la lluvia de Misiones, que está más abajo.
7. **Una causa aparece solo si hoy pasa lo mismo que cuando se midió.** Si hoy el río no baja, la sección no va.
8. **Con menos de `causa_minima_pct` % no se escribe:** es casi tirar una moneda. Con menos de `temporadas_minimas` temporadas (en `razones`), tampoco; con menos de 8 el detalle dice "solo N temporadas".
9. **Si la causa suma menos de `aporte_minimo_pct` puntos** a lo que pasa sin mirarla, el detalle dice "agrega poco".
10. **Una previsión que no se midió** no lleva % ni entra en el promedio.
11. **"Si llueve el doble"**: "igual bajaría" solo si baja más que el margen de ese día. Si no, "no sabemos si bajaría". Tampoco se afirma "ya no bajaría". Vale para toda la página.
12. **Formosa, Clorinda y Asunción** no llevan "bajaría". Si río arriba ya baja y está medido, dicen que subiría menos que la semana pasada. Si eso se cumplió menos de 8 de cada 10 veces, no hay sección.
13. **De dónde salen los números:** ríos, `data/razones.json`; lluvia, `data/razones_lluvia.json`; errores, `data/calidad_datos.json`, el mismo número en toda la página; total, `data/acuerdo.json`. Si falta un archivo o una causa, esa parte no aparece.
14. **La lluvia prevista a 7 días es una sola en toda la página:** el promedio de la NOAA y MET Noruega desde mañana (`basin.rain_check`). La cuenta de la altura sigue con Open-Meteo.
15. **No se repite en "Ver las pruebas":** "si no llueve más" y "Lo que no sabemos" van allá solo si esta sección no aparece.
16. Las noticias no entran: no cambian ningún cálculo.
17. **El margen lleva cuánto acertó en esta crecida,** con el número de la ciudad (`fall.certainty.range_this_flood`, de `data/prueba_1998.json`, a 7 días). Va en "Ver los números", en la leyenda de la zona gris y en "cuánto creerle". A la vista, en Corrientes, Paso de la Patria e Itatí, el margen dice cuánto más alto viene quedando el río que lo calculado. En Formosa, Clorinda y Asunción dice hasta dónde puede llegar: la más alta de nuestras dos cuentas.
18. **"Cuándo dejaría de subir"** (`deja_de_subir`) va solo acá, en Clorinda, Asunción y Formosa: ni en los recuadros ni en la curva. Son dos fechas, contadas desde el máximo de Concepción. **Dejar de subir no es bajar:** dice "por un tiempo". Con menos de 8 temporadas no lleva %: dice "Solo N casos". Si Concepción está más alta que en todo lo medido, se avisa a la vista que puede ser más tarde. Si aparece, reemplaza a "no sabemos qué día empezaría a bajar".
19. **Si hoy el río está más alto que en todas las temporadas anteriores de ese puerto** (`data/alturas_historicas.json`), al lado de la probabilidad dice "Medido con el río más bajo que ahora". Se ve también con la sección cerrada (`total_warning`). Sale y se va solo, con el dato del día, en cualquier ciudad. El % no se saca: es lo que pasó en días parecidos, pero no se muestra nunca sin el aviso.
20. **Los renglones cortos de arriba no repiten la sección.** Si la sección aparece, se saca "a favor" (Concepción ya baja) y los mm de la lluvia del Alto Paraná: queda qué pasa si llueve el doble. Lo que va en contra no se saca nunca.

## El colchón: cuando un dato falta o está mal

- **Una altura de un puerto vecino** se deduce con los puertos de al lado (`scripts/completar.py`), hasta 1 a 7 días según el puerto, con su margen y diciendo "deducida, no medida". Pasado ese límite, no se completa.
- **La altura de la propia ciudad no se deduce.** Se muestra la última medida, con su fecha.
- **El promedio histórico del día no sirve para la altura del río:** erra de 1 a 4,5 m. Para la lluvia más allá de lo que alcanza la previsión, sí se usa lo típico de la época.
- **Un dato muy distinto de sus vecinos** se marca dudoso. No se borra ni se corrige a mano.
- **Si se cae toda una fuente no se inventa:** último dato con su fecha.
- **No hay un "datos confiables al 80 %".** Cada fuente lleva su error medido (`data/calidad_datos.json`).
- Los históricos originales no se reescriben: las correcciones van aparte, en `data/correcciones_datos.json`.

### El pasado se corrige una sola vez
- **El original queda como se bajó.** Cada corrección se guarda aparte con serie, fechas, valor viejo y nuevo, motivo, fuente, quién la comprobó y cuándo.
- **Una sola función lee la historia:** `scripts/pasado.py`. Ningún programa abre los originales por su cuenta.
- **"Aprobada" se aplica; "dudosa" solo se anota.** Es dudosa cuando no se sabe cuál de dos puertos está mal.
- **Una corrección aprobada no se vuelve a hacer.** Si el original cambia y ya no coincide, se respeta el nuevo y se avisa (`corregir_pasado.py --control`).
- **Si una lectura está mal y no hay otra medida, el día queda vacío.** No se le suma el metro que falta.
- **La cuenta del pronóstico sigue con los originales** (`historia_corregida`: falso). Se cambia solo en un reajuste, si gana en temporadas no vistas y con todas las mediciones hechas de nuevo.

### El pasado se completa solo
Después de cada actualización, `scripts/sumar_dias.py` suma los días que faltan a `data/pasado_diario.json`: las alturas de los 11 puertos, el caudal de Yacyretá, los 13 caudales de Brasil y la lluvia de los 14 afluentes. Los controles los midió el analista; los límites están en `pasado_diario` y las mediciones en `docs/METODO.md`, "El pasado, día por día".
- **El original no se toca.** Solo se llena un día vacío. `scripts/pasado.py` une todo al leer, y encima pone las correcciones.
- **Hoy nunca entra:** el día tiene que haber terminado en Argentina. La lluvia de ayer todavía no existe: queda vacía y se llena sola 2 o 3 días después.
- **Si falta un día,** queda vacío y se vuelve a buscar en cada corrida. Nunca 0, ni el de al lado, ni uno deducido. Si se saltearon días, se completan solos hasta 45 días para atrás; la lluvia, hasta 4 meses.
- **Provisorio y firme.** Las alturas y los caudales quedan firmes a los `firme_dias` días; la lluvia, a los `lluvia_firme_dias`, porque la NASA la retoca. Antes de eso, si la fuente cambia el valor, vale el nuevo. Siempre se anota en `revised` el viejo, el nuevo y cuándo. Después de firme, un cambio va solo a `data/correcciones_datos.json`, con su prueba.
- **Lo dudoso no entra:** se anota en `doubtful` con el motivo. Es dudoso si:
    - está fuera de rango;
    - salta en un día más de lo que ese puerto o ese río salta casi nunca (`salto_dia_m`, `caudal_veces`);
    - no coincide con lo que se deduce de los vecinos (`contra_vecinos_m`);
    - está `quieto_dias` días igual mientras un vecino se mueve;
    - copia a un vecino `copia_dias` días seguidos.
- **Un salto que los tres días siguientes confirman, entra solo.** Lo quieto y lo copiado no: lo mira una persona. Si estaba bien, se agrega en las correcciones con el valor viejo vacío.
- **Siempre la misma fuente** con que se armó cada historia. Nunca una de respaldo, la prensa ni un sensor: meten un escalón.
- **Correrlo dos veces da lo mismo,** y si falla no frena la página.
- **No cambia el pronóstico.** La cuenta de cada día sigue leyendo los originales (`historia_corregida`: falso). Los días sumados se usan en los controles y en el próximo reajuste.
- **Los originales ya no se bajan de nuevo todos los meses:** eso reescribía la lluvia y los caudales, y podía mover el pronóstico sin que nadie lo viera. `historia.yml` busca solo El Niño. Bajar todo es a mano, con la opción "todo", antes de un reajuste o si se agrega un afluente.

### Alturas viejas de informes y diarios
- Se guardan en `data/alturas_de_prensa.json` con fecha, lugar, altura, enlace, cita corta y estado. **No entran en ninguna cuenta:** sirven para controlar las series y saber máximos y fechas.
- **"Confirmado"** pide dos fuentes independientes, abiertas y leídas, con el día, el lugar y la altura. Notas que se copian valen por una.
- **Lo leído solo en el texto del buscador no confirma nada:** dice "visto en el buscador, sin abrir la fuente".
- Sin el día exacto, no se acepta. No se completa entre dos noticias.
- La altura de un puerto de enfrente apoya el dato, pero no lo confirma: es otro lugar.

## Cómo se prueba si acertamos

- **La nota sale de todas las crecidas,** no de una. 1983, 1992, 1998, 2016 y la actual se muestran una por una.
- **El río bajo va aparte** y nunca se promedia con una crecida: daría un error lindo que no dice nada.
- **Cada día usa solo lo que se sabía ese día.** La cuenta no vio esa temporada ni las dos vecinas.
- **Con lluvia típica es la prueba honesta; con la lluvia que cayó es el techo.** No se mezclan.
- **"Le gana" solo si** erra menos que el mejor de dos métodos simples ("igual que hoy" y "sigue al ritmo de 3 días") y gana en 2 de cada 3 temporadas. Si empata o pierde, también se publica.
- **Una crecida es un solo caso,** aunque cruce el 1 de julio. Se dice cuántas son, no cuántos días.
- **Lo que salió** (`scripts/medir_1998.py`, `data/prueba_1998.json`): a 7 días le ganamos a los dos métodos simples en todas las crecidas probadas. A 30 días en el Paraná perdimos en 1983 y casi empatamos en 1998: esa altura no se da como segura. Antes del máximo la cuenta queda corta. La fecha del máximo a 14 días no sirve en el Paraná.
- **En esta crecida el rango acierta menos de lo que promete** (4 a 8 de cada 10 a 7 días). Se dice con el número de esta crecida.
- Si se cambia la cuenta, se corre de nuevo esta prueba y se compara.
- **La escala de la nota ya está fijada** en `docs/METODO.md`, "La nota de 1 a 10". No se cambia para que dé mejor.
- **La escala de la nota de 1 a 10 se escribe antes de ver los resultados,** y va separada por plazo y por grupo de ciudades.

## Para no volver atrás

- **Este documento es el corazón del proyecto.** Si una regla no está acá, no existe; si el programa hace otra cosa, manda este documento y se corrige el programa.
- Todo lo que se descubre o se decide se escribe acá el mismo día, antes de publicar. Los números y lo que se probó y se descartó, en `docs/METODO.md`.
- Ningún cambio se publica sin su regla escrita y, si se puede, una prueba que avise si alguien la rompe.
- Antes de probar una idea, buscarla en `docs/METODO.md`.
