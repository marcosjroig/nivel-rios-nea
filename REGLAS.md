# Reglas de cálculo y de texto

Este archivo manda. Lo leen las personas, las herramientas de IA y **también el programa**: el bloque `json` de abajo es la configuración real (`scripts/reglas.py` lo carga en cada corrida). Si cambiás un número acá, cambia la página.

## 1. Qué se mira, en este orden
1. **El río hoy:** altura en cada ciudad y cuánto cambió en 1, 3 y 7 días. Fuente: INA.
2. **Lo que viene de arriba:** caudal de Yacyretá, Itaipú, Iguazú y Paraguay, y los días que tarda en llegar.
3. **El afluente del afluente:** 14 cuencas (`data/subcuencas.json`). De cada una: lluvia que cayó, lluvia normal para la fecha y lluvia prevista. Del lado de Brasil también el caudal diario de los ríos (ONS). Los afluentes del Paraguay no tienen escalas oficiales al día: ahí solo se usa la lluvia, y se dice.
4. **La historia:** 78 crecidas desde 1970 y la lluvia diaria desde 1981.
5. **El Niño:** índice ONI de NOAA. Se compara la lluvia, la altura el mismo día del año y lo que hizo el río después, contra los otros El Niño fuertes (`fuerte_oni`) y contra los años sin El Niño.
6. **Noticias:** solo dan contexto o un dato que ninguna fuente oficial tiene. Nunca cambian un cálculo.

## 2. Cómo se calcula cuándo baja
1. **Días 1 a 7:** dos cuentas. Una usa los cambios de caudal río arriba, corridos por el tiempo de viaje. La otra usa la lluvia caída y la prevista. Hasta el día 3 pesan igual; al día 7 vale solo la segunda (`corto_plazo`). Formosa todavía usa solo la primera.
2. **Desde el día 8** se combinan dos cuentas:
   - **Historia:** cómo bajaron las crecidas parecidas. Las de El Niño cuentan triple en un año de El Niño.
   - **Lluvia y afluentes:** qué pasó otras veces con esta altura, esta lluvia, este El Niño y la lluvia que falta caer. En Corrientes es el promedio de dos: una mira la lluvia de **cada uno de los 14 afluentes**; la otra, la lluvia por grupos más el **caudal de Itaipú y del Iguazú**. Si la ONS no manda el caudal, queda la primera sola.
   - **Dato nunca visto:** si un dato es más raro que `tope_dato_raro` (en desvíos), cuenta como ese tope. La cuenta no puede saber qué pasa con algo que nunca vio.
3. **Cuánto pesa cada una:** en Corrientes, hasta el día 14 manda la lluvia y los afluentes; después entra la historia de a poco, hasta 35 % desde el día 30. La cuenta usa también la altura del Paraguay. En el Paraguay, si la crecida es grande manda la lluvia; si es chica, la historia. Sale de la prueba con crecidas pasadas.
4. **La lluvia que falta caer:** los primeros días, el pronóstico. Después, tres escenarios sobre lo típico de El Niño en ese mes: poca, normal y mucha. "Poca" y "mucha" son los bordes entre los que cayeron 6 de cada 10 períodos de El Niño desde 1981.
5. **El rango de fechas nunca puede ser más angosto que el error medido** (`margen_minimo_dias`).
6. **En un año de El Niño, el final del rango tampoco puede ser antes de lo que tardaron 8 de cada 10 crecidas con El Niño** (`borde_lento_nino`), ni antes de lo que tardó el más rápido de los El Niño fuertes que a esta fecha ya tenían el río sobre evacuación.
7. **No se da una fecha a más de `horizonte_maximo_dias`.** Si el rango se pasa, se dice que puede tardar más de cuatro meses.
8. **Un afluente "crece" o "afloja"** según su caudal de la última semana si hay medición. Si no hay, según la lluvia por día: últimos 10 días más el pronóstico de 7, contra los 20 días anteriores.
9. **La sombra de la curva** nunca es más angosta que el error medido con otros años (`data/prueba_diaria.json`): ahí adentro cayó el río 8 de cada 10 veces.
10. **La prueba se hace parado en cada día de río alto**, sin saber si ese día era el pico. Comparar desde el pico hace creer que la bajada ya empezó.
11. Entre ciudades se comparan caudales o cambios, nunca alturas. Cada puerto tiene su propio cero.

## 3. Cómo se escribe el "por qué"
Cada gráfica y cada tabla lleva un texto que explica por qué dice lo que dice. El programa lo arma con los datos del momento, en este orden, y **si falta un dato, esa frase no se escribe**:

1. **Qué hace el río hoy.** "Entre el 27 y el 28/12 subió 4 cm." Siempre con las fechas de las lecturas, nunca "desde ayer": la última puede ser de hace dos días.
2. **Por qué, un paso arriba.** "Por el Paraná viene menos agua: Yacyretá bajó de X a Y."
3. **Por qué, dos pasos arriba.** "El Paraguay crece porque en su cuenca media llovieron X mm desde el 1 de octubre; lo normal son Y."
4. **Qué viene.** Lluvia prevista para 7 días, contra lo normal.
5. **A qué velocidad.** "Entre tal y tal fecha bajaría unos X cm por día."
6. **Qué puede cambiarlo.** Fecha con poca lluvia, normal y mucha.
7. **Qué dice la historia.** Con El Niño y sin El Niño, con la cantidad de casos.
8. **Cuánto le creemos.** El error medido en crecidas pasadas.

El resumen cambia según la situación. Se usa la primera que se cumpla:

| Situación | Cómo empieza |
|---|---|
| La cuenta da 3 cm más o más | "El río puede crecer unos X cm más, porque…" |
| Bajó 5 cm o más en 7 días (`texto_bajando_m`) | "El río ya está bajando: X cm en 7 días." y "Seguiría bajando porque…" |
| Está normal, a más de 1 m de evacuación | Si cambió menos de 5 cm en 7 días (`texto_bajando_m`): "El río está quieto y lejos de la marca de evacuación." Si subió más: "El río subió X cm en 7 días, pero está lejos de la marca de evacuación." No se habla de cuándo sale. |
| El resto | "El río está cerca de su punto más alto, porque…" y "Debería frenar porque…" |

- "Seguiría bajando" solo se escribe si el río ya está bajando. Si está quieto: "Podría bajar un poco". Si no: "Debería frenar".
- Después van los cm por día de cada tramo, con su principio y su fin: "entre tal y tal fecha bajaría unos X cm por día". El motivo de que baje más lento se dice **una sola vez**.
- Cierra con el rango: "entre tal y tal fecha"; "como pronto tal fecha, y si llueve mucho puede tardar más de cuatro meses"; "como pronto tal fecha, y si llueve lo típico tardaría más de cuatro meses"; o "seguiría sobre la marca de evacuación por más de cuatro meses".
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
- Si el rango es ancho (`rango_ancho_dias`), se muestra primero el rango y después la fecha más probable.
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

Seguridad y claridad para el vecino:
- **Qué hacer y a quién llamar va en el aviso de arriba:** "Esta página no ordena evacuar. Si Defensa Civil te avisa o ves que el agua se acerca, salí. En Argentina: 103." El teléfono se puede tocar para llamar y cambia con la ciudad (`emergencias`). El aviso también dice siempre que la página no reemplaza a los organismos oficiales.
- **De dónde salen los teléfonos** (revisados el 29/12/2026). Un teléfono solo se cambia o se agrega con una fuente oficial:
  - Argentina, 103, Defensa Civil: [ENACOM, números especiales](https://www.enacom.gob.ar/numeros-especiales_p811), [Corrientes](https://seguridad.corrientes.gob.ar/home/direccion-de-defensa-civil), [Formosa](https://www.formosa.gob.ar/defensacivil) y [Misiones](http://www.proteccioncivil.misiones.gob.ar/index.php/telefonos-para-emergencias/).
  - Paraguay, 911, número único de emergencias en todo el país: [Ley 4739](https://www.bacn.gov.py/leyes-paraguayas/3143/crea-el-sistema-911-de-atencion-despacho-y-seguimiento-de-comunicaciones-de-emergencias).
- **Nunca "sale de evacuación":** parece una orden. Se dice "baja de la marca de evacuación", y en la tarjeta va la altura de esa ciudad: "Baja de la marca de evacuación (7 m)".
- **De dónde sale cada dato, en palabras del vecino:** "Medido", "Satélite y modelos" (la lluvia), "Cálculo nuestro", "Dicho por el INA" (o el organismo que corresponda) y "Dicho por la prensa". "API" solo aparece en la pestaña Técnico, como nombre del índice de humedad previa, y ahí se explica.
- **Desagües:** "Puede salir agua por las alcantarillas", no "reflujo".
- **Cuándo se midió va al lado de la altura:** "Medido el 28/12 a las 0 h; ahora puede estar distinto." El título dice "hoy" solo si la lectura es de hoy.
- **Cuándo se actualizó la página** va al lado de cuándo se midió: son dos cosas distintas.
- **Junto a la altura del cartel de arriba** va cuánto cambió entre las dos últimas lecturas, con sus fechas: "Subió 4 cm, del 27 al 28/12".
- **El récord se avisa en "Hoy",** además de en "Qué pasará". Si ya se superó, se dice. Si nuestra cuenta lo pasa, va en condicional y con su rango: "podría pasar el récord". Si el dato es de la prensa, se dice "según la prensa".
- **La etiqueta de cada altura sale del origen de ese dato,** en la curva, su leyenda y su tabla: "Medido (INA)" o "Dicho por la prensa (Infobae)". Nunca se escribe fija.
- **"Ver los números"** va en orden de fecha. Los días que calcula el INA llevan también nuestro cálculo, y cada fila dice de quién es.
- **Si no se puede calcular cuánto subiría,** se dice qué nos falta saber: "cuánta agua pasa por Formosa con cada altura del río", no "falta la curva altura-caudal".
- **Si no hay datos,** el mensaje es para el vecino: qué hacer y a quién llamar. Nada de programación.
- **Un dato viejo** (más de `dato_viejo_horas`) dice "Dato viejo", con su fecha, también en el mapa y en "Lo que viene de río arriba". Ningún otro texto lo tapa.
- **Si falla una fuente que entra en la cuenta,** se avisa arriba cuál es y de qué fecha es el dato que se usa. Las noticias, el pronóstico oficial del INA y la altura de Puerto Iguazú se muestran pero no entran en ninguna cuenta: si fallan, se dice solo en Fuentes.
- **En la lista de fuentes** van solo las que se usan en ese momento.

## 4. Configuración (la lee el programa)
```json
{
  "el_nino": {"umbral_oni": 0.5, "fuerte_oni": 1.4},
  "modelo": {
    "corrientes": {"propio": "corrientes", "puertos": ["itaibate", "itati", "paso_patria", "iguazu"], "niveles": ["clorinda", "iguazu"], "frenado": "clorinda", "lluvia": ["paraguay_medio", "parana_medio", "parana_alto"], "evac_m": 7.0},
    "paso_patria": {"propio": "paso_patria", "puertos": ["itaibate", "itati", "iguazu", "corrientes"], "niveles": ["clorinda", "iguazu"], "frenado": "clorinda", "lluvia": ["paraguay_medio", "parana_medio", "parana_alto"], "evac_m": 7.0},
    "itati": {"propio": "itati", "puertos": ["itaibate", "paso_patria", "iguazu", "corrientes"], "niveles": ["clorinda", "iguazu"], "frenado": "clorinda", "lluvia": ["parana_medio", "parana_alto"], "evac_m": 7.5},
    "clorinda": {"propio": "clorinda", "puertos": ["corrientes"], "niveles": ["corrientes"], "lluvia": ["paraguay_arriba", "pantanal"], "evac_m": 6.0},
    "formosa": {"propio": "formosa", "puertos": ["clorinda", "corrientes"], "niveles": ["clorinda"], "lluvia": ["paraguay_arriba", "pantanal"], "evac_m": 8.3}
  },
  "certeza": {"objetivo": 0.8, "punto_mas_alto": 0.8, "temporadas_minimas": 8, "temporadas_para_mostrar": 5, "dias_minimos_esta_crecida": 5, "esta_crecida_hasta_dia": 14, "redondeo_pct": 5, "dias_de_la_chance": [7, 10, 14, 16, 21, 30, 45, 60], "bordes_del_rango": [0.1, 0.9], "desvio_maximo_de_la_chance_pct": 15, "maximo_pct": 95},
  "dias_de_la_cuenta": [1, 2, 3, 5, 7, 10, 14, 16, 21, 30, 45, 60],
  "suavizar_dias": [21, 30],
  "probado_desde_m_bajo_evacuacion": 3,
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
  "temporada_desde": "10-01",
  "dato_viejo_horas": 36,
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
- La lluvia de más de dos semanas no se puede pronosticar: por eso hay tres escenarios.
- En el verano de 1982/83, con El Niño fuerte, Corrientes tardó más de cinco meses en bajar de 7 m y la cuenta daba semanas.
- Las superficies de los afluentes son aproximadas y falta la revisión de un hidrólogo.
- La lluvia histórica (NASA POWER) y la pronosticada (Open-Meteo) son estimaciones por satélite y modelos, no pluviómetros.

## 6. Para cambiar algo
Editar este archivo y correr `python -m pytest`. Si se toca el cálculo, correr también `python scripts/calibrar_lluvia.py` y `python scripts/backtest_diario.py`, y mirar si el error baja. Si no baja, no se pone.
