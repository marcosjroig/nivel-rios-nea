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
1. **Días 1 a 7:** cambios de caudal río arriba, corridos por el tiempo de viaje.
2. **Desde el día 8** se combinan dos cuentas:
   - **Historia:** cómo bajaron las crecidas parecidas. Las de El Niño cuentan triple en un año de El Niño.
   - **Lluvia y afluentes:** qué pasó otras veces con esta altura, esta lluvia acumulada en cada grupo de afluentes, este El Niño y la lluvia que falta caer.
3. **Cuánto pesa cada una:** en Corrientes, mitad y mitad, y la cuenta usa también la altura del Paraguay. En el Paraguay, si la crecida es grande manda la lluvia; si es chica, la historia. Sale de la prueba con crecidas pasadas.
4. **La lluvia que falta caer:** los primeros días, el pronóstico. Después, tres escenarios sobre lo típico de El Niño en ese mes: poca, normal y mucha. "Poca" y "mucha" son los bordes entre los que cayeron 6 de cada 10 períodos de El Niño desde 1981.
5. **El rango de fechas nunca puede ser más angosto que el error medido** (`margen_minimo_dias`).
6. **En un año de El Niño, el final del rango tampoco puede ser antes de lo que tardaron 8 de cada 10 crecidas con El Niño** (`borde_lento_nino`), ni antes de lo que tardó el más rápido de los El Niño fuertes que a esta fecha ya tenían el río sobre evacuación.
7. **No se da una fecha a más de `horizonte_maximo_dias`.** Si el rango se pasa, se dice que puede tardar más de cuatro meses.
8. **Un afluente "crece" o "afloja"** según su caudal de la última semana si hay medición. Si no hay, según la lluvia por día: últimos 10 días más el pronóstico de 7, contra los 20 días anteriores.
9. Entre ciudades se comparan caudales o cambios, nunca alturas. Cada puerto tiene su propio cero.

## 3. Cómo se escribe el "por qué"
Cada gráfica y cada tabla lleva un texto que explica por qué dice lo que dice. El programa lo arma con los datos del momento, en este orden, y **si falta un dato, esa frase no se escribe**:

1. **Qué hace el río hoy.** "Desde ayer subió 4 cm."
2. **Por qué, un paso arriba.** "Por el Paraná viene menos agua: Yacyretá bajó de X a Y."
3. **Por qué, dos pasos arriba.** "El Paraguay crece porque en su cuenca media llovieron X mm desde el 1 de octubre; lo normal son Y."
4. **Qué viene.** Lluvia prevista para 7 días, contra lo normal.
5. **A qué velocidad.** "Entre tal y tal fecha bajaría unos X cm por día."
6. **Qué puede cambiarlo.** Fecha con poca lluvia, normal y mucha.
7. **Qué dice la historia.** Con El Niño y sin El Niño, con la cantidad de casos.
8. **Cuánto le creemos.** El error medido en crecidas pasadas.

Reglas de redacción:
- Castellano simple. Nada de "residuo", "percentil", "aforo" ni "datum".
- Todo número lleva unidad y con qué se compara.
- Un cálculo propio se dice como estimación. Nunca "va a bajar", sino "bajaría".
- Nunca se escribe una fecha exacta sin su rango. Si el rango es ancho (`rango_ancho_dias`), se muestra primero el rango y después la fecha más probable.
- El texto no reemplaza a Defensa Civil ni dice que ya pasó el peligro.

## 4. Configuración (la lee el programa)
```json
{
  "el_nino": {"umbral_oni": 0.5, "fuerte_oni": 1.4, "peso_crecidas_nino": 3},
  "peso_lluvia": {"parana": {"fijo": 0.5}, "paraguay": {"desde_exceso_m": 0.9, "hasta_exceso_m": 1.5}},
  "margen_minimo_dias": {"parana": {"antes": 3, "despues": 14}, "paraguay": {"antes": 7, "despues": 21}},
  "lluvia_comparada": {"muchisima": 1.5, "mucha": 1.15, "poca": 0.85},
  "borde_lento_nino": 0.8,
  "aporte_afluente": {"dias_recientes": 10, "dias_previos": 20, "crece": 1.25, "afloja": 0.75, "cambio_caudal": 0.1},
  "rango_ancho_dias": 21,
  "horizonte_maximo_dias": 120,
  "volver_a_subir_m": 0.3,
  "temporada_desde": "10-01",
  "dato_viejo_horas": 36,
  "grupo_que_explica": {"paraguay": "paraguay_medio", "parana": "parana_medio"},
  "nombres_grupos": {
    "paraguay_medio": "la cuenca media del Paraguay (Apa, Jejuí, Manduvirá, Tebicuary y Chaco)",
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
Editar este archivo y correr `python -m pytest`. Si se toca el cálculo, correr también `python scripts/calibrar_lluvia.py` y mirar si el error baja.
