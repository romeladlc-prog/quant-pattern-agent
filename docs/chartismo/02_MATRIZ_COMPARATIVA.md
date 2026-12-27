# 2. Matriz comparativa y combinaciones

## Figuras sintéticas

360 series y 45.954 barras: 12 figuras con 20 ejemplos cada una, 60 casi-figuras y 60 paseos aleatorios. Cada detección cuenta solo desde la barra en que realmente se conoce. Cada biblioteca se evalúa en las figuras que dice detectar, con sus valores por defecto.

| Detector | Precisión | Recall | F1 (IC 95 %) | Retraso mediano frente a la ruptura | Falsas por 1.000 barras de azar | Desaparecen | ms por 1.000 barras |
|---|---|---|---|---|---|---|---|
| Prototipo Quant, confirmado | 0,14 | 0,81 | 0,24 (0,22–0,27) | 0 | 40,1 | 0 % | 183 |
| ChartPatternRecognitionLib, confirmado | 0,14 | 0,44 | 0,21 (0,17–0,26) | +1 | 12,6 | 0 % | 391 |
| stock-pattern | 0,34 | 0,11 | 0,17 (0,11–0,24) | −1 | 2,6 | no medido | 7.232 |
| Prototipo Quant, candidato | 0,09 | 0,71 | 0,15 (0,13–0,17) | −6 | 58,4 | 0 % | 192 |
| crypto-chart-patterns | 0,05 | 0,57 | 0,09 (0,07–0,10) | −4 | 105,6 | 0,4 % | 668 |
| neurotrader888 | 0,04 | 0,47 | 0,07 (0,05–0,09) | 0 | 22,8 | 0 % | 30 |
| price-action-lib | 0,01 | 0,35 | 0,02 (0,02–0,02) | −6 | 256,1 | 32 % | 1.460 |
| TradingPatternScanner | 0,01 | 0,76 | 0,01 (0,01–0,02) | −11 | 252,3 | no medido | 31 |

`chart_patterns` se midió aparte por lento, en 70 series: ningún acierto.

**El F1 global no sirve para ordenar bibliotecas.** Los aciertos se cuentan solo en las figuras que cada una declara, pero las falsas alarmas en las 360 series, lo que perjudica a las que declaran pocas, como neurotrader888. «Desaparecen» se mide repitiendo barra a barra e incluye figuras cuyo borde solo se mueve; en neurotrader888 y el prototipo el 0 % se apoya en las comprobaciones con barras reales. La elección se basa en la tabla por figura:

| Figura | Mejor opción MIT | Precisión / recall | Prototipo confirmado |
|---|---|---|---|
| Hombro-cabeza-hombro | neurotrader888 | 0,56 / 0,95 | 0,50 / 0,95 |
| Hombro-cabeza-hombro invertido | neurotrader888 | 0,49 / 0,95 | 0,47 / 0,95 |
| Doble suelo | ChartPatternRecognitionLib | 0,26 / 0,60 | 0,19 / 0,95 |
| Triángulo simétrico | crypto-chart-patterns | 0,27 / 0,50 | 0,08 / 0,80 |
| Cuñas | ChartPatternRecognitionLib | 0,09–0,11 / 0,70 | 0,05 / 0,50–0,60 |
| Rectángulo | ChartPatternRecognitionLib | 0,50 / 0,05 | 0,71 / 1,00 |
| Banderas | neurotrader888 | 0 / 0 | 0,16–0,21 / 0,70–0,80 |

**Cómo leerlo.** Las figuras y el prototipo son del mismo autor, así que el recall del prototipo está favorecido. Parte de las "falsas" son figuras que el azar dibuja de verdad alrededor de la figura plantada. Los intervalos solo cubren el muestreo de series. Ninguna cifra mide rentabilidad.

## Líneas de tendencia

144 líneas de 72 figuras. Error al proyectar la línea en la barra anterior a la ruptura.

| Método | Línea encontrada | Dentro de ½ ATR | Error mediano (ATR) | ms |
|---|---|---|---|---|
| Pivotes de Quant y ajuste lineal | 100 % | 72 % | 0,30 | 8,9 |
| neurotrader888 | 100 % | 51 % | 0,47 | 0,5 |
| pytrendline | 82 % | 30 % | 0,84 | 45,8 |
| trendln | 12 % | 6 % | 0,52 | 1,3 |

El trazado en zigzag de las figuras favorece a los pivotes de Quant.

## Barras reales de Alpaca

SIP, diarias, 01/01/2016 a 31/12/2019: AAPL, ADBE, AMD, AMZN, AVGO, BAC, COST, CSCO, CVX, DIA, GLD y GOOGL (12.072 barras). Se compara cada serie con sus mismas velas en orden aleatorio. No se midió nada posterior a la detección y no se abrieron datos sellados.

| Detector | Figuras por 1.000 barras | En velas desordenadas | Relación | Desaparecen | Cambios al añadir barras |
|---|---|---|---|---|---|
| neurotrader888 | 25,7 | 25,3 | 1,02 | 0 % | 0 de 132 |
| Prototipo, candidato | 71,7 | 74,6 | 0,96 | 0 % | 0 de 132 |
| Prototipo, confirmado | 51,5 | 53,8 | 0,96 | 0 % | 0 de 132 |
| price-action-lib* | 296,2 | 277,5 | 1,07 | 23,5 % | se mide en la columna anterior |
| crypto-chart-patterns* | 112,1 | 101,7 | 1,10 | 0,6 % | se mide en la columna anterior |

\* Solo las últimas 200 barras de cada activo. `stock-pattern` no corre en Windows y ChartPatternRecognitionLib se añadió después: ninguno se midió con datos reales.

- **Esta relación es solo descriptiva y no indica si hay figuras.** Lo comprueba un control con [`run_control.py`](../../poc/chart_patterns/run_control.py): en series repletas de figuras plantadas, el prototipo confirmado encuentra *menos* que en sus velas desordenadas.

  | Relación original / desordenada (IC 95 %) | Con figuras plantadas | Paseos aleatorios |
  |---|---|---|
  | neurotrader888 | 1,15 (1,07–1,23) | 0,97 (0,92–1,02) |
  | Prototipo, candidato | 0,66 (0,59–0,72) | 1,08 (0,99–1,19) |
  | Prototipo, confirmado | 0,62 (0,55–0,69) | 1,06 (0,96–1,19) |

- Las relaciones reales no llevan intervalo, porque solo se guardaron totales, y las marcadas con * salen de 2.400 barras.
- Un [estudio clásico](https://www.nber.org/papers/w7613) mide si los rendimientos cambian después de la figura, no cuántas hay. Esa es la pregunta de #17.
- **Dos detectores causales coinciden en 1 hombro-cabeza-hombro**, de 20 y 39. La definición exacta de la figura pesa más que la biblioteca.
- Sin verdad de referencia no se informan precisión ni recall reales.

TA-Lib se midió en 34 activos hasta el 31/12/2019 (34.204 barras): 0 fallos en 57.828 comprobaciones, 11 de 11 ejemplos de manual y alguna etiqueta en el 79,6 % de las barras.

## Combinaciones

Horas equivalentes totales del motor, con las mismas 107 horas de trabajo propio en todas. Las filas C y D son juicio técnico, no medición.

| Combinación | Detectores | Total | Frente a hacerlo todo | Comentario |
|---|---|---|---|---|
| A. Todo propio | 136 | 243 | 0 | Punto de comparación |
| **B. TA-Lib, neurotrader888 y reglas de ChartPatternRecognitionLib** | 98 | **205** | **−38** | Recomendada: una dependencia nueva |
| C. TA-Lib, pytrendline, price-action-lib y ChartPatternRecognitionLib en C++ | 156 | 263 | +20 | La combinación sugerida como ejemplo: cuatro sistemas de pivotes que reconciliar y corregir |
| D. TA-Lib y stock-pattern | 85 | 192 | −51 | Obliga a GPL-3.0 y a rehacer el retraso y el recall |

Desglose de C: TA-Lib 12, pytrendline 24, price-action-lib 86, enlace C++ 34. De D: TA-Lib 12, líneas 10, stock-pattern 63.

Los modelos de imagen (números 10 a 13) no se suman a ninguna: les falta licencia, explicación o una separación limpia de datos.
