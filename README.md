# Nivel de los Ríos NEA

Tablero gratuito y de código abierto sobre los ríos Paraná y Paraguay en el litoral noreste argentino. Se elige la ciudad (Corrientes, Paso de la Patria, Itatí, Posadas, Formosa, Clorinda o Asunción) y se ve qué le llega de río arriba. Un link terminado en `#formosa` abre directo esa ciudad. Hecho para vecinos, y para que cualquier técnico, programador o municipio pueda auditarlo.

> **Aviso.** No reemplaza los partes ni las alertas oficiales de Prefectura Naval Argentina, INA, EBY o Defensa Civil. Las estimaciones son orientativas y pueden fallar. No tomar decisiones de evacuación con esta página: seguir siempre a Defensa Civil.

## Ponerlo en línea, gratis
1. Crear en GitHub un repositorio **público** llamado `nivel-rios-nea`, vacío.
2. En *Settings → Pages → Source*, elegir **GitHub Actions**.
3. Subir esta carpeta:
   ```
   git init -b main && git add . && git commit -m "Primera versión"
   git remote add origin https://github.com/USUARIO/nivel-rios-nea.git
   git push -u origin main
   ```
El push corre las pruebas, baja los datos y publica el sitio. Después se actualiza solo cada 3 horas y hace commit solo si cambió algo.

## Probarlo en la computadora
```
pip install -r requirements.txt
python -m pytest
python scripts/fetch_and_balance.py            # con red
python scripts/fetch_and_balance.py --offline  # con los últimos insumos guardados
python -m http.server 8000                     # abrir http://localhost:8000/web/
```

## Qué hay en cada lugar
| Ruta | Contenido |
|---|---|
| `data/estado_parana.json` | Lo que muestra la página. Validado con `schema/estado_parana.schema.json` |
| `data/insumos.json` | Último dato válido de cada fuente; es el respaldo cuando una falla |
| `data/calibracion.json` | Curva H-Q, tiempos de viaje, coeficientes y márgenes |
| `data/crecidas.json` | 78 crecidas desde 1970 y cómo bajó cada una |
| `data/history/` | Una foto por día, para auditoría y backtesting |
| `data/noticias.json` | Lecturas de prensa cargadas a mano, de baja confianza |
| `scripts/fuentes.py` | Conectores, uno por fuente |
| `scripts/motor.py` | Cálculos puros, sin red |
| `REGLAS.md` | **Reglas de cálculo y de texto. El programa lee su configuración de acá** |
| `scripts/reglas.py`, `cuenca.py`, `lluvia.py` | Reglas, afluentes, El Niño y efecto de la lluvia |
| `scripts/backtest_diario.py` | Prueba la estimación en cada día de río alto de otros años. Escribe `data/prueba_diaria.json` |
| `scripts/bajar_caudales.py`, `impacto_afluentes.py` | Caudales oficiales de Brasil desde 2000 y qué hace el río cuando llueve en cada afluente |
| `scripts/porque.py` | Los textos "Por qué decimos esto" |
| `scripts/bajada.py` | Cuándo baja, según las crecidas pasadas. Se prueba con `scripts/backtest.py` |
| `scripts/textos.py` | Explicaciones en palabras comunes |
| `scripts/estado.py` | Arma el JSON final |
| `web/` | HTML, SVG y JavaScript sin compilar. El dibujo de la cuenca está en `topologia.js` |

El método, los supuestos y los errores medidos están en [docs/METODO.md](docs/METODO.md).

## Fuentes
INA (API a5 y pronóstico), ONS Brasil (Itaipú y afluentes), Open-Meteo (lluvia prevista), NASA POWER (lluvia desde 1981), NOAA (El Niño) y GDELT (noticias, solo contexto). Prefectura se usó en la carga inicial, pero no se consulta desde GitHub porque su sitio no responde a esos servidores.

Para una lectura de prensa, agregar a `data/noticias.json`:
`{"series": "h_asuncion", "at": "2026-12-29T07:00-03:00", "value": 9.25, "url": "https://..."}`. Solo se usa donde no hay fuente oficial.

## Pendiente
- Lectura automática de Asunción.
- Historial propio para Itatí, Paso de la Patria y Asunción: hoy usan el del puerto vecino.
- Turbinado y vertido de Yacyretá por separado.
- Superficies y coeficientes de escorrentía: hoy son supuestos, falta revisión de un hidrólogo.
- Ampliar aguas abajo (Goya, Santa Fe, Rosario).

## Créditos
La calibración usó series públicas del INA y la ONS reunidas en [Altura_Barranqueras-](https://github.com/sergio-v69/Altura_Barranqueras-), de sergio-v69. [Cota Cero](https://github.com/arielbenz/cotacero) sirvió de referencia sobre la API del INA. No se copió código de ninguno.

Licencia del código: MIT. Los datos pertenecen a cada organismo.
