# Crecidas y bajantes del Paraná y el Paraguay, día por día

Tablero gratuito y de código abierto sobre los ríos Paraná y Paraguay en el litoral noreste argentino. Se elige la ciudad (Corrientes, Paso de la Patria, Itatí, Posadas, Formosa, Clorinda o Asunción) y se ve qué le llega de río arriba. Un link terminado en `#formosa` abre directo esa ciudad. Hecho para vecinos, y para que cualquier técnico, programador o municipio pueda auditarlo.

**Página:** https://marcosjroig.github.io/nivel-rios-nea/

> **Aviso.** No reemplaza los partes ni las alertas oficiales de Prefectura Naval Argentina, INA, EBY o Defensa Civil. Las estimaciones son orientativas y pueden fallar. Esta página no ordena evacuar. Si Defensa Civil te avisa o ves que el agua se acerca, salí. En Argentina: 103. En Paraguay: 911.

Este README junta todas las reglas del proyecto. Hay otros dos documentos:
- **[REGLAS.md](REGLAS.md): la configuración que lee el programa.** Los números se cambian ahí, no acá.
- **[docs/METODO.md](docs/METODO.md):** las fórmulas, las pruebas y las tablas de error completas.

Si este README no coincide con `REGLAS.md` en un cálculo o en un número, manda `REGLAS.md`.

## Índice
1. [Reglas del proyecto](#1-reglas-del-proyecto)
2. [Reglas de los datos](#2-reglas-de-los-datos)
3. [Reglas de cálculo](#3-reglas-de-cálculo)
4. [Reglas de texto](#4-reglas-de-texto)
5. [Reglas de diseño](#5-reglas-de-diseño)
6. [Reglas para cambiar algo](#6-reglas-para-cambiar-algo)
7. [Cada cuánto se actualiza](#7-cada-cuánto-se-actualiza)
8. [Probarlo y ponerlo en línea](#8-probarlo-y-ponerlo-en-línea)
9. [Mapa de archivos](#9-mapa-de-archivos)
10. [Límites y errores medidos](#10-límites-y-errores-medidos)
11. [Pendientes](#11-pendientes)
12. [Créditos y licencia](#12-créditos-y-licencia)

## 1. Reglas del proyecto
- Es gratuito, abierto y comunitario. No puede depender de servicios pagos.
- El aviso de arriba tiene que estar siempre en la página y en este README, con el teléfono de emergencias. Los teléfonos salen de una fuente oficial, anotada en `REGLAS.md`.
- No se inventan datos ni fechas. Si algo falta, se dice qué falta.
- No se dice que algo funciona si no se lo vio funcionar.
- Todo tiene que poder auditarse: los datos, las reglas y el código están en este repositorio.

## 2. Reglas de los datos

### De dónde sale cada cosa
| Fuente | Qué aporta | Confianza |
|---|---|---|
| INA | Alturas, caudales, niveles de alerta y pronóstico oficial | Alta |
| ONS Brasil | Caudal de Itaipú y de 5 afluentes brasileños | Alta |
| NOAA | Índice de El Niño (ONI) | Alta |
| NASA POWER | Lluvia caída, por día, desde 1981 | Media |
| Open-Meteo | Lluvia prevista, hasta 16 días | Media |
| GDELT | Noticias, solo como contexto | Baja |
| DMH Paraguay | Altura de Asunción, Concepción y Rosario, una por día. Las tres entran en la cuenta de Clorinda y Formosa | Alta |
| INA, reporte diario | Qué espera el INA en cada tramo; se lee solo | Alta |

Prefectura se usó en la carga inicial. No se consulta desde GitHub porque su sitio no responde a esos servidores.

### Qué se hace con ellos
1. **Orden de confianza:** primero la medición o el parte oficial, después el cálculo propio, al final la prensa.
2. **Trazabilidad:** todo dato lleva su tipo de fuente, su hora y su confianza.
3. **Dato viejo:** a las 36 horas (`dato_viejo_horas`) se marca como viejo, con su fecha, en todos los lugares donde aparece. Se sigue mostrando. No son 24 porque el INA publica una lectura por día.
4. **Si una fuente falla,** se usa su último dato válido, con su fecha original. Si entra en la cuenta, se avisa arriba cuál falló y de qué fecha es el dato; si no, como las noticias, se dice solo en Fuentes. La pantalla nunca queda en blanco.
5. **Cada puerto tiene su propio cero.** Nunca se suman ni se comparan alturas de puertos distintos. Entre puertos se comparan caudales (m³/s) o cambios de altura.
6. **Formosa, Clorinda y Asunción** son escalas distintas. Sus lecturas no se mezclan.
7. **El agua va siempre aguas abajo.** Lo que pasa arriba se compara con lo de abajo corrido por los días de viaje.
8. **Desborde y desagües son dos problemas.** El desborde se mira contra los niveles de alerta y evacuación del puerto. Los desagües, contra la altura a la que el río entra por las alcantarillas. La lluvia que cae en la ciudad carga los desagües; no se traduce a centímetros del río.
9. **Las noticias nunca cambian un cálculo.**
10. **Los valores imposibles se descartan,** y cada escala se confirma contra el nombre de su estación cuando el INA lo informa.

Para cargar una altura de prensa, agregar a [data/noticias.json](data/noticias.json):
`{"series": "h_asuncion", "at": "2026-12-29T07:00-03:00", "value": 9.25, "url": "https://..."}`

## 3. Reglas de cálculo
Los números entre paréntesis en `letra de código` son nombres de la configuración. Su valor está en [REGLAS.md, sección 4](REGLAS.md#4-configuración-la-lee-el-programa).

### Qué se mira, en orden
1. El río hoy, y cuánto cambió en 1, 3 y 7 días.
2. El agua que viene en camino: Yacyretá, Itaipú, Iguazú y Paraguay.
3. Los 14 afluentes, uno por uno: por qué crece cada río.
4. La historia: 78 crecidas desde 1970 y la lluvia diaria desde 1981.
5. El Niño: este año contra los otros.
6. Las noticias, solo como contexto.

### Caudales y días de viaje
- **Represas:** lo que sale es lo turbinado más lo vertido. Lo que entra y no sale queda en el lago.
- **Agua sin medir:** se calcula por descarte, lo que sale menos lo que entra, siempre con su margen. Si falta una entrada, no se calcula. Si no cierra, se avisa.
- **De caudal a altura:** solo con la curva del INA para Corrientes. Fuera de esa curva se avisa que el valor está extrapolado.
- **De lluvia a centímetros:** se pasa primero a caudal, según cuánta agua ya tenía el suelo. Los cm no se suman entre cuencas, porque parte de esa agua ya está en el río. Con el Paraguay muy crecido se avisa "es un cálculo aproximado".

| Hasta Corrientes, desde | Días | Origen |
|---|---|---|
| Yacyretá | 3 a 4 | Medido |
| Itaipú | 3 a 6 | Medido |
| Iguazú | 3 a 7 | Medido |
| Paraguay en Clorinda | 0 a 5 | Medido, pero con respuesta difusa |
| Lluvia en la cuenca del Paraguay | 7 a 10 | Supuesto |

Son ventanas orientativas, no horas exactas.

### Los 14 afluentes
- **Van al Paraná (7):** Paranaíba, Grande, Tietê, Paranapanema, Ivaí y Piquirí, Iguazú, Misiones y este de Paraguay.
- **Van al Paraguay (7):** Alto Paraguay y Pantanal; Apa, Aquidabán, Ypané y Jejuí; Chaco; centro de Paraguay (Manduvirá); Tebicuary; Pilcomayo; Bermejo.
- De cada uno se mira la lluvia caída, la normal para la fecha y la prevista.
- Hay caudal diario de siete: Paranaíba, Grande, Tietê, Paranapanema, Ivaí y Piquirí, Iguazú (ONS) y Alto Paraguay (ANA, en Porto Murtinho).
- **"Crece" o "afloja":** manda el caudal de la última semana, si está medido. Si no, se compara la lluvia de estos días y la prevista con la de antes (`aporte_afluente`).
- Lo que hizo el río otras veces cuando llovió fuerte en un afluente es **lo que pasó**, no cuánta agua puso ese afluente. Casi siempre llovía en varios a la vez.

### Hasta dónde se habla
- **Días 1 a 16, "Pronóstico"** (`pronostico_dias`): altura, margen y cuánto acertó en otros años.
- **Días 17 a 30, "Lo que puede pasar"** (`horizonte_maximo_dias`): sin altura exacta ni fecha única, con tres casos: llueve poco, lo normal o mucho.
- **Después del día 30:** no hay curva. Para "bajó un metro" y "bajó de la marca" va una fecha estimada, con su rango y cuánto se cumplió, mirando hasta 120 días (`scripts/fechas.py`).

### La cuenta
- **Una por ciudad:** Corrientes, Paso de la Patria, Itatí, Clorinda y Formosa.
- **Qué mira:** cuánto cambió el río ahí y en los puertos cercanos, la altura del otro río, la lluvia de los afluentes (caída y por caer), la época del año y El Niño.
- **De qué aprende:** de lo que pasó en los días de río alto desde 1981 (Formosa, desde 2006).
- **Cómo aprende:** la computadora mira qué pasó después de cada uno de esos días y ajusta cuánto pesa cada dato. Después se prueba en temporadas que no vio.
- **Clorinda con el río alto** (a menos de 1,5 m de la marca, o más alto): usa solo lo aprendido en días así, 5.124 días de 38 temporadas. En la prueba erró menos: 33 → 31 cm a 16 días. En las demás ciudades esa idea erró más y no se usa.
- **Cuentas más complicadas:** se probaron árboles, vecinos parecidos y una red chica. Ninguna ganó en forma pareja, así que no están. Los números están en [docs/METODO.md](docs/METODO.md#la-parte-que-aprende-sola).
- **Cuándo se rehace:** una vez por año, después de la crecida. No se reentrena sola.
- **Si un puerto vecino no contesta,** entra una cuenta de respaldo con su propio error medido.
- **Lluvia más rara que `tope_dato_raro`:** cuenta como ese tope. A lo que ya subió el río no se le pone tope.

### Casos de lluvia
Primero se usa la lluvia prevista, que llega al día 16. Después hay tres casos sobre lo típico de El Niño en ese mes: **poca, normal y mucha**. "Poca" y "mucha" son los bordes entre los que cayeron 6 de cada 10 períodos de El Niño desde 1981.

### El Niño
Se compara la lluvia desde el 1 de octubre, la altura el mismo día del año y lo que hizo el río después. Siempre contra los otros El Niño fuertes (`fuerte_oni`) y contra los años sin El Niño.

### Cuánto acierta
1. **"Qué tan seguro: 8 de 10"** quiere decir que, al probar la cuenta con otros años, 8 de cada 10 veces la realidad cayó dentro de lo que se muestra.
2. Se muestra el número más bajo entre todos los años, los días con el Paraguay alto y esta crecida.
3. Se dice igual en todos los recuadros, con diez puntitos. Lo que no llega a 8 de 10 no se muestra.
4. La chance de una fecha ("4 de cada 10") se muestra solo si en otros años lo que dijo se pareció a lo que pasó.
5. Ninguna fecha estimada va sola: lleva su rango y cuántas veces se cumplieron rangos así.
6. Hay una frase por ciudad (en computadora, debajo de las fechas; en celular, en la "i" de la curva): lo más útil que se cumplió 8 de cada 10 veces o más. Si ninguna llega, se dice que es poco segura.

El detalle está en [REGLAS.md, sección 2](REGLAS.md#2-cómo-se-calcula).

### Ciudades sin cuenta propia
- **Asunción** copia los cambios esperados en Clorinda, nunca las alturas. No lleva porcentaje: falta medir cuánto acierta.
- **Posadas** no tiene pronóstico de crecida: está sobre el lago de Yacyretá y la altura la maneja la represa.

## 4. Reglas de texto
Cada gráfica y cada tabla de datos lleva un cuadro **"Por qué decimos esto"**. Lo arma el programa con los datos del momento. **Si falta un dato, esa frase no se escribe.**

### Orden
1. Qué hace el río hoy.
2. Por qué: qué pasa un paso arriba.
3. Por qué crece ese afluente: qué pasa dos pasos arriba.
4. Qué lluvia viene, contra lo normal.
5. A cuántos cm por día bajaría, y entre qué fechas.
6. Qué puede cambiarlo: poca, normal o mucha lluvia.
7. Qué dice la historia, con y sin El Niño, y en cuántos casos.
8. Cuánto creerle: el error medido.

La curva muestra primero un resumen. El detalle se abre aparte.

### Cómo empieza el resumen
Se usa la primera situación que se cumpla:

| Situación | Cómo empieza |
|---|---|
| La cuenta da 3 cm más o más | "El río puede crecer unos X cm más, porque…" |
| Bajó 5 cm o más en 7 días (`texto_bajando_m`) | "El río ya está bajando: X cm en 7 días." |
| Está normal, a más de 1 m de evacuación | "El río está quieto y lejos de la marca de evacuación", si cambió menos de 5 cm en 7 días. Si subió más, se dice cuánto. No se habla de cuándo sale. |
| El resto | "El río está cerca de su punto más alto, porque…" |

Posadas tiene su propio texto. El cierre da el rango ("entre tal y tal fecha"), la fecha estimada con su rango y la chance a 30 días, o "en más de la mitad de los caminos que simulamos sigue sobre la marca hasta después de tal fecha".

### Redacción
- Castellano simple. Para el vecino, nada de "residuo", "percentil", "aforo" ni "datum". Lo técnico va en la pestaña Técnico.
- Todo número lleva unidad y con qué se compara. Todo "sube" o "baja" dice en cuánto tiempo.
- Primero la lluvia que viene ahora; después lo que pasó en otras crecidas.
- "Bajaría", nunca "va a bajar".
- Ninguna fecha va sola: lleva su rango. Si no hay datos para un rango honesto, no se da la fecha.
- Las tarjetas, la curva y los textos empiezan a bajar el mismo día: el primero que la curva pinta como bajada. Si el INA espera otra fecha, se dan las dos.
- La causa que se nombra es siempre un río que llega a esa ciudad.
- La lluvia prevista se compara con la de otras veces en la misma cantidad de días: 5 con 5.
- Si el rango es ancho (`rango_ancho_dias`), va primero el rango y después la fecha más probable.
- El motivo de que baje más lento se dice una sola vez.
- Se escribe "Río Paraguay, en Clorinda" cuando es agua que viene de arriba, no "Clorinda" a secas.
- El texto nunca dice que ya pasó el peligro. Tampoco "sale de evacuación", que parece una orden: se dice "baja de la marca de evacuación (7 m)", con la altura de cada ciudad.
- Junto a la altura va cuándo se midió. Los cambios llevan las fechas de las lecturas, no "desde ayer".
- Cada dato dice de dónde sale: "Medido", "Modelos de lluvia", "Cálculo nuestro", "Dicho por el INA" o "Dicho por la prensa".

## 5. Reglas de diseño
- **No se cambian** el dibujo ni los colores de la gráfica del río y del mapa animado. A la gráfica solo se le puede sacar información, nunca cambiarle los trazos. Si un cálculo nuevo necesita mostrarse, va en los cuadros que ya existen.
- **Cinco partes, en este orden y nada más** (pedido por el dueño el 29/12/2026): 1. altura; 2. mapa del río; 3. curva, con el porqué y los recuadros; 4. "Lo que viene de río arriba", una sola tabla; 5. lluvia de 3 días. Qué va en cada una: `REGLAS.md`, sección 3.
- **En computadora** van en dos columnas: a la izquierda la altura y el mapa, que acompaña al deslizar; a la derecha la curva y lo que viene; abajo, la lluvia.
- **El color dice algo:** rojo, sobre la marca o sube; verde, baja; naranja, meseta y dato viejo; azul, lo que se toca. Siempre con una flecha o una palabra. Lo que sobra o falta de lluvia no va en rojo ni en verde.
- **En celular** va todo en una columna. A 390x780 el cuadro de la altura, cerrado, ocupa menos de un tercio de la pantalla y el mapa empieza en la primera pantalla.
  - Se detecta solo (`cel` en `app.js`): celular parado, acostado y tableta parada. Una tableta acostada ve la versión de computadora. Al girar se reacomoda sin recargar.
  - Las partes se mueven de verdad, no solo a la vista, para que el lector de pantalla y el teclado sigan el mismo orden.
  - Tiene que entrar en 320, 390 y 430 px, y acostado.
- **Nada se borra:** los textos y las tablas largas están en `#guardado` y se abren con la "i" de cada parte (`HOJAS`), una sola por parte. No se repiten: es el mismo cuadro, prestado. De dónde sale cada parte está en `FUENTES`; una fuente nueva se agrega ahí.
- **Siempre a la vista:** la casita, qué día se midió la altura, "Qué tan seguro", el rango de fechas, "Dato viejo" y una fuente que falló y entra en la cuenta. Adentro de la flechita: la hora de la medición, el récord, el teléfono y que la página no ordena evacuar.
- **Rojo solo para problemas.** Las flechas de agua son celestes.
- El agua animada va siempre aguas abajo. Nunca se da vuelta una flecha para mostrar que el río sube.
- Hay un botón para pausar. Si el sistema pide menos movimiento, el agua sigue y los halos dejan de latir.
- Cada punto del mapa se abre con clic, Enter o Espacio, y se cierra con Esc o clic afuera.
- El panel ("Ver detalle", desde la ventanita del mapa) tiene **3 pestañas**: **Resumen de situación**, **Técnico** y **Fuentes**. En la página nunca se usa la palabra "Fácil".
- La curva tiene que mostrar cuándo baja, no solo la subida. **Dos barras verdes punteadas** marcan cuándo dejaría de subir y cuándo empezaría a bajar (qué es cada una: `REGLAS.md`, sección 3). Sus carteles van en una franja arriba del dibujo.
- **Las ventanas** se cierran con la X, tocando afuera, con Esc y con el botón Atrás del teléfono, y se vuelve al botón de donde se abrieron, sin mover la página. La del mapa es chica: altura, cuánto cambia, cuándo se midió y dos botones.
- Siempre se ve la antigüedad de la última lectura, y un aviso si falló una fuente que entra en la cuenta.
- Tiene que andar en computadora y en celular.
- **En la curva, con el dedo:** tocar o arrastrar muestra el valor, que queda al soltar. El cartelito no tapa la línea, no va debajo del dedo ni sale de la pantalla: aparece al pie de la gráfica o justo encima. Deslizar hacia arriba mueve la página.
- **Los carteles de la curva** no se cortan ni se pisan. Si uno no entra, se mueve el texto, nunca el dibujo.
- **El panel:** la X se ve siempre; el botón Atrás del teléfono lo cierra; al cerrar se vuelve al botón de donde se abrió, sin mover la página. En celular la animación se detiene mientras el panel tapa el mapa.
- **Si una tabla no entra,** un aviso dice que sigue hacia el costado. En celular cada fila de una tabla ancha se lee como una ficha.
- **Para tocar con el dedo:** botones de 44 px de alto y enlaces de 24 como mínimo. El mapa queda como está.
- **Si la señal es mala:** la letra de internet no frena la página. Se muestra enseguida la última copia guardada, con su fecha, y a los 20 segundos se deja de esperar. Si no hay copia, se dice "Revisá la señal", con un botón para reintentar y los teléfonos de emergencias.
- La dirección guarda la ciudad. No hay menú: la casita de arriba lleva al principio, también desde las ventanas.

## 6. Reglas para cambiar algo
1. **Leer antes** este archivo, `REGLAS.md` y `docs/METODO.md`.
2. **Un cambio chico por vez.** Se termina y se verifica antes de empezar el siguiente.
3. **Los números de configuración se cambian en [REGLAS.md](REGLAS.md).** Toda regla o número nuevo va ahí, y el programa lo lee de ahí.
4. **Correr las pruebas:** `python -m pytest`.
5. **Si se toca el cálculo, medir** contra las crecidas pasadas (ver [sección 8](#8-probarlo-y-ponerlo-en-línea)). La prueba se hace parado en cada día de río alto, sin saber si ese día era el pico y sin conocer la lluvia futura.
6. **Si el error no baja, no se pone.** Se cuenta que se probó y no sirvió.
7. **Anotar el error antes y después** en `docs/METODO.md`.
8. **Publicar y verificar:** la acción de GitHub terminó bien, y la página publicada muestra el cambio en computadora y en celular. El mapa y la curva se ven igual que antes.

## 7. Cada cuánto se actualiza
| Qué | Cuándo |
|---|---|
| Datos y página ([update.yml](.github/workflows/update.yml)) | Cada 3 horas, y en cada push a `main` |
| Lluvia caída (NASA POWER) | Alrededor de una vez por día, dentro de esa misma acción |
| Lluvia histórica, El Niño y caudales de Brasil ([historia.yml](.github/workflows/historia.yml)) | Una vez por mes |
| Página ya abierta en el navegador | Vuelve a buscar los datos cada 10 minutos |
| Diseño nuevo en una página ya abierta | Se recarga sola, una vez, cuando nadie la está usando. Al publicar, `scripts/version.py` deja la huella de `web/` en `version.json` y la página la compara |

La acción corre las pruebas, baja los datos, guarda solo si cambió algo y publica. Si GitHub falla al publicar, prueba otra vez a los 30 segundos. Las pruebas corren cuando cambia el código, no en la actualización de cada 3 horas; si fallan, no publica. La calibración no se rehace sola: se corre a mano.

## 8. Probarlo y ponerlo en línea

### En la computadora
```
pip install -r requirements.txt
python -m pytest
python scripts/fetch_and_balance.py            # con red
python scripts/fetch_and_balance.py --offline  # con los últimos insumos guardados
python -m http.server 8000                     # abrir http://localhost:8000/web/
```

### Medir el error, si se toca el cálculo
```
pip install numpy pandas
python scripts/calibrar_lluvia.py   # ajusta las cuentas; escribe data/modelo_lluvia.json
python scripts/medir_certeza.py     # mide errores, porcentajes y chances; escribe data/certeza.json
python scripts/medir_fechas.py      # mide las fechas estimadas (Brier); escribe data/fechas.json
python scripts/medir_frase.py       # mide si se cumple la frase de cada ciudad; escribe data/frase.json
python scripts/comparar_cuentas.py  # compara la cuenta con sus variantes; no escribe nada
pip install scikit-learn lightgbm
python scripts/aprendizaje_banco.py # compara cuentas más complicadas; escribe data/aprendizaje_banco.json
```

### En línea, gratis
1. Crear en GitHub un repositorio **público** llamado `nivel-rios-nea`, vacío.
2. En *Settings → Pages → Source*, elegir **GitHub Actions**.
3. Subir esta carpeta:
   ```
   git init -b main && git add . && git commit -m "Primera versión"
   git remote add origin https://github.com/USUARIO/nivel-rios-nea.git
   git push -u origin main
   ```

El push corre las pruebas, baja los datos y publica el sitio.

## 9. Mapa de archivos
| Ruta | Contenido |
|---|---|
| [REGLAS.md](REGLAS.md) | Reglas de cálculo y de texto, y la configuración que lee el programa |
| [docs/METODO.md](docs/METODO.md) | Método, supuestos y errores medidos |
| **Datos** | |
| `data/estado_parana.json` | Lo que muestra la página. Se valida con `schema/estado_parana.schema.json` |
| `data/insumos.json` | Último dato válido de cada fuente; es el respaldo cuando una falla |
| `data/calibracion.json` | Curva altura-caudal, tiempos de viaje, márgenes del balance y ciudades |
| `data/modelo_lluvia.json` | Coeficientes de la cuenta de lluvia |
| `data/subcuencas.json` | Los 14 afluentes, sus superficies y puntos de lluvia |
| `data/crecidas.json` | 78 crecidas desde 1970 y cómo bajó cada una |
| `data/alturas_historicas.json`, `lluvia_historica.json`, `caudales_historicos.json`, `oni.json` | Las series de historia |
| `data/fechas.json` | Errores con que se simulan los caminos del río, y qué tan buenas fueron las fechas (Brier) |
| `data/certeza.json` | Cuánto erró y cuánto acertó la cuenta, con días y temporadas |
| `data/aprendizaje_banco.json` | Cuánto erró cada cuenta que se probó, con días y temporadas |
| `data/aprendizaje_prevista.json` | La lluvia que se preveía en 606 días de río alto (NOAA GEFS), solo para probar |
| `data/frase.json` | Cuántas veces se cumplió la frase de cada ciudad |
| `data/impacto_afluentes.json` | Qué hizo el río cuando llovió en cada afluente |
| `data/history/` | Una foto por día, para auditar y probar |
| `data/pronosticos_publicados.json` | El pronóstico que se publicó cada día (últimos 60), para compararlo con lo que pasó. Lo escribe `scripts/publicados.py` |
| `data/tope.json` | Cuánto sumarle al punto más alto para no quedarse corto 8 de cada 10 veces. Lo escribe `scripts/medir_tope.py` |
| `data/evidencia.json` | Cuántas veces se cumplieron las pruebas de "¿Por qué bajaría?". Lo escribe `scripts/medir_evidencia.py` |
| `data/noticias.json` | Alturas de prensa cargadas a mano. Hoy está vacío: solo se usa si se corta una fuente oficial |
| `data/estaciones_ina.json` | Lista de escalas del INA en la cuenca |
| **Programa** | |
| `scripts/fetch_and_balance.py` | Entrada: baja, calcula, valida y guarda |
| `scripts/fuentes.py` | Conectores, uno por fuente |
| `scripts/motor.py` | Balances, curva altura-caudal y alertas. Sin red |
| `scripts/cuenca.py`, `lluvia.py` | Afluentes, El Niño y efecto de la lluvia |
| `scripts/bajada.py` | La curva, el punto más alto y cuándo baja |
| `scripts/certeza.py`, `frase.py` | El porcentaje, la chance y la frase de cada ciudad |
| `scripts/porque.py`, `textos.py` | "Por qué decimos esto" y "Resumen de situación" |
| `scripts/reglas.py` | Lee la configuración de `REGLAS.md` |
| `scripts/estado.py` | Arma el JSON final |
| `scripts/version.py` | Al publicar, pone la huella de `web/` para que las páginas abiertas sepan que hay un diseño nuevo |
| `scripts/aprendizaje_banco.py`, `aprendizaje_prevista.py` | Prueban otras cuentas y bajan pronósticos viejos de lluvia |
| `scripts/calibrar_lluvia.py`, `medir_certeza.py`, `medir_fechas.py`, `medir_frase.py`, `comparar_cuentas.py`, `impacto_afluentes.py` | Calibran y prueban |
| `scripts/bajar_historia.py`, `bajar_alturas.py`, `bajar_caudales.py`, `listar_estaciones.py` | Bajan la historia |
| **Página y pruebas** | |
| `web/` | HTML, SVG, canvas y JavaScript sin compilar. El dibujo de la cuenca está en `topologia.js` |
| `tests/` | Pruebas automáticas, sin red |

## 10. Límites y errores medidos

### Cuánto erra la altura
Error medio en cm con el río sobre la marca de evacuación, probado en otros años sin conocer la lluvia que venía. En Formosa se suman los días a menos de un metro de la marca. Sale de [data/certeza.json](data/certeza.json).

| Días | Corrientes | Paso de la Patria | Itatí | Clorinda | Formosa |
|---|---|---|---|---|---|
| 1 | 3 | 3 | 4 | 2 | 2 |
| 3 | 7 | 9 | 11 | 4 | 4 |
| 7 | 18 | 20 | 30 | 11 | 9 |
| 10 | 28 | 34 | 49 | 17 | 15 |
| 14 | 45 | 48 | 66 | 26 | 17 |
| 16 | 49 | 49 | 72 | 31 | 21 |
| 30 | 76 | 76 | 78 | 50 | 63 |
| Días probados | 523 | 539 | 354 | 1.912 | 539 |
| Temporadas | 12 | 15 | 13 | 23 | 8 |

En esta crecida, a 7 días, erró más: 25 cm en Corrientes, 27 en Formosa y 47 en Clorinda. El Paraguay subió más de lo que daba la cuenta.

### Cuánto acierta
En qué parte de los casos la realidad cayó dentro del margen. El número que se ve en la página es el más bajo que corresponde.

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

### Lo que hay que decir siempre
- La lluvia prevista acierta bien una semana, poco hasta el día 11 y casi nada desde el 12.
- En el verano de 1982/83, con El Niño fuerte, Corrientes tardó más de cinco meses en bajar de 7 m. En esos días la cuenta de hoy, a 30 días, acertó 5 de cada 10 veces.
- La lluvia sale de modelos corregidos con mediciones, no de pluviómetros.
- Las superficies de los afluentes son aproximadas. Cuánta de esa lluvia llega al río es un supuesto.
- Los afluentes del Paraguay no tienen caudal al día: ahí solo se mira la lluvia.
- El 28/12/2026 el balance de agua de Corrientes no cerraba, por unos 13.000 m³/s. La página lo avisa.
- Por encima de 8,27 m en Corrientes, la curva altura-caudal es una extrapolación.
- Sobre 7 m en Corrientes hay solo 12 temporadas para probar. El porcentaje puede estar corrido unos 10 puntos.

## 11. Pendientes

**Cálculo**
- Afluente por afluente en m³/s: se probó y no bajó el error. Hace falta caudal medido al día en los afluentes del Paraguay.
- Buscar si se puede anticipar que el río casi no baje en 30 días, como en 1982 y 2015. Hoy se da la chance de que casi no baje, y se avisa que en los El Niño fuertes pasó más seguido.
- Historial propio para Asunción: Paraguay publica una altura por día desde 1904 (unas 44.900). Falta bajarla y medir la cuenta.

**Datos**
- Caudales del Ivaí y Piquirí, y de los afluentes del Paraguay.
- Lluvia oficial de pluviómetros (SMN, INA, DMH) al día, para controlar la de los modelos. Los de la NOAA casi se cortan en agosto de 2025.
- **Alturas del Paraguay todavía más arriba:** Porto Murtinho y Ladário, para ver si ayudan a 30 días. Concepción, Rosario y Asunción ya están en la cuenta. También falta probar si sirven para Corrientes.
- Turbinado y vertido de Yacyretá por separado.
- Superficies oficiales de los afluentes, y revisión de un hidrólogo de cuánta lluvia llega al río.
- Noticias: GDELT rechaza consultas seguidas. Consultarlo menos o usar otra fuente gratuita.
- Enlace al documento municipal con la altura a la que fallan los desagües de Corrientes.

**Programa y textos**
- La tabla y la lista de afluentes muestran en Formosa, Clorinda y Asunción todos los del Paraguay, también el Tebicuary, que desemboca unos 45 km más abajo de Formosa. Falta decidir cuáles mostrar en cada ciudad.

**Más adelante**
- Ampliar aguas abajo (Goya, Santa Fe, Rosario).

## 12. Créditos y licencia
La calibración usó series públicas del INA y la ONS reunidas en [Altura_Barranqueras-](https://github.com/sergio-v69/Altura_Barranqueras-), de sergio-v69. [Cota Cero](https://github.com/arielbenz/cotacero) sirvió de referencia sobre la API del INA. No se copió código de ninguno.

Licencia del código: [MIT](LICENSE). Los datos pertenecen a cada organismo.
