# 1. Auditoría individual

Cada repositorio se leyó y se ejecutó en el SHA indicado, fuera de Quant. Los SHA completos están en [`repos.json`](../../poc/chart_patterns/repos.json). Clases: **A** reutilización directa, **B** adaptación, **C** referencia de arquitectura, **D** referencia algorítmica, **E** descartar.

## Lo que Quant ya tiene

| Pieza | Dónde | Consecuencia |
|---|---|---|
| Pivotes con barra de confirmación | `src/structure/swings.py` | No importar otro detector de pivotes |
| Niveles, rupturas, compresión y huecos | `src/structure/` | No importar soportes horizontales |
| Estados de candidata a invalidada, evidencia y puntaje | `src/patterns/base.py`, `engine.py` | La capa nueva se conecta aquí |
| Prueba de que barras futuras no cambian el pasado | `tests/test_pattern_causality.py` | Toda pieza externa debe pasarla |
| Dibujos y Fibonacci en el visor | `poc/visual/` | Solo falta pintar las figuras |

Faltan todas las figuras geométricas clásicas, las líneas inclinadas, las velas y los armónicos. Las siete familias actuales describen comportamientos (ruptura, agotamiento, divergencia), no figuras, y no hay ninguna duplicada.

## Los 14 repositorios pedidos

### 1. ChartPatternRecognitionLib: B y D
`sroehling/ChartPatternRecognitionLib` · `d9bd25c0` · 22/04/2019 · MIT

- **Código útil:** doble suelo, taza con y sin asa, triángulos, cuñas, rectángulo y base ascendente. Lo mejor son sus validadores pequeños y combinables (`patternMatchValidator/`) y las reglas de separación entre pivotes de `WedgeScannerEngine`.
- **Calidad:** C++ con Boost, un autor, sin actividad reciente. Compila hoy con dos cabeceras añadidas y pasa sus 62 pruebas, con gráficos reales de casos conocidos.
- **Ciencia:** separa la figura en formación de la que ya rompió. Las confirmadas no desaparecieron nunca al añadir barras (0 de 82); las que están en formación se redibujan en cada barra. No tiene hombro-cabeza-hombro ni doble techo.
- **Decisión:** portar reglas y casos a Python con atribución. Enlazar el C++ exigiría compilarlo en Windows y mantenerlo.

### 2. stock-pattern: D (solo ideas)
`BennyThadikaran/stock-pattern` · `85c710da` · 02/12/2025 · **GPL-3.0**

- **Código útil:** el catálogo más completo y activo: triángulos, hombro-cabeza-hombro, dobles, banderas, VCP y armónicos. Pasa sus 11 pruebas.
- **Ciencia:** solo evalúa la última barra antes de la ruptura. Fue el más preciso (0,34) y el que menos falsas alarmas dio, a cambio de encontrar el 11 % de las figuras. Sus pivotes se conocen cinco barras después.
- **Decisión:** copiar o enlazar su código llevaría a distribuir Quant bajo GPL-3.0. Su sucesor, `precise-patterns`, tiene la misma licencia. Sirve la lección: el filtro estricto es lo que da precisión.

### 3. price-action-lib: E
`nashit8421/price-action-lib` · `e94b4a4b` · 02/09/2025 · MIT

- **Código útil:** velas, figuras, soportes, FVG, bloques de órdenes y perfil de volumen en 6.900 líneas, **sin ninguna prueba** y con tres commits.
- **Ciencia:** el 32 % de sus detecciones desaparece después en datos sintéticos y el 24 % en datos reales. En hombro-cabeza-hombro salta un pico y toma otro como hombro izquierdo; los umbrales de pendiente dependen del precio; banderas, tazas y formas en V usan barras futuras; el campo `confirmed` siempre es falso.
- **Decisión:** corregirlo cuesta tanto como escribirlo.

### 4. pytrendline: E
`ednunezg/pytrendline` · `d575f958` · 12/11/2024 · MIT

- Busca líneas entre todas las parejas de puntos y trata siempre la última barra como pivote.
- Sus pruebas fallan con pandas 2.2.3 y con pandas 3.
- Su error al proyectar la línea fue de 0,84 ATR, frente a 0,30 del ajuste sobre pivotes de Quant, y tarda cinco veces más.

### 5. TA-Lib: A
`TA-Lib/ta-lib-python` · `47f855c5` · 04/12/2026 · BSD-2-Clause (núcleo en C, `38e2d860`, BSD-3-Clause)

- **Código útil:** 61 reconocedores de velas. Muy activo. Pasa 2.134 pruebas; dos fallaron por ejecutarlas fuera de su carpeta de fuentes. Hay paquete para Python 3.12 en Windows y Linux, sin compilar nada.
- **Ciencia:** 38.308 comprobaciones sintéticas y 57.828 con barras reales, sin un solo cambio al añadir barras. Tarda entre 4 y 9 ms por cada 1.000 barras con las 61 funciones.
- **Límite:** pone alguna etiqueta en el 80 % de las barras reales. Solo aporta con un filtro de contexto (nivel, tendencia, volatilidad).

### 6. Crypto Chart Patterns: D
`tysoncung/crypto-chart-patterns` · `1601b0c8` · 05/05/2026 · MIT

- Reglas simples y legibles sobre cinco extremos, derivadas del esquema de `samchaaa`. Pasa 9 pruebas; otras 5 necesitan Binance.
- Fecha las figuras una mediana de 7 u 8 barras antes de que puedan conocerse. Su canal horizontal depende del precio y cerca de 100 dólares no se activa nunca.

### 7. TradingPatternScanner: E
`white07S/TradingPatternScanner` · `57e5396c` · 02/08/2023 · **CC BY-NC-SA 4.0**

- Marca grupos de tres barras y usa la barra siguiente. Dio 252 falsas alarmas por cada 1.000 barras de azar. La licencia prohíbe el uso comercial.

### 8. chart_patterns: E
`zeta-zetra/chart_patterns` · `44f8baa3` · 08/07/2024 · **sin licencia**

- El nombre es genérico; esta es la coincidencia más probable. Umbrales absolutos pensados para EURUSD, unos 30 segundos por cada 1.000 barras y ningún acierto en una muestra reducida de 70 series.

### 9. pyharmonics: E
`niall-oc/pyharmonics` · `63351217` · 12/03/2025 · **licencia que prohíbe el uso**

- El archivo `LICENSE` dice que está prohibido a cualquier persona; el paquete se declara MIT. Con esa contradicción no se puede usar. Los picos se confirman con barras futuras.

### 10. Stockmarket-pattern-detection: E
`foduucom/Stockmarket-pattern-detection` · `25817397` · 07/10/2023 · sin licencia

- Solo contiene un README y configuración. El modelo YOLOv8 está en Hugging Face y [se pidió cambiar su licencia a AGPL-3.0](https://huggingface.co/foduucom/stockmarket-pattern-detection-yolov8/discussions/1), la que usa [Ultralytics](https://ultralytics.com/licenses). Lee capturas de pantalla, no barras: no permite comprobar cuándo se conoció la figura.

### 11. StockPatternCNN: E
`L4GN/StockPatternCNN` · `39fa54ce` · 09/03/2026 · MIT, archivado

- Predice precios, no reconoce figuras. Reparte los archivos al azar entre entrenamiento y prueba y declara ganancia "con las predicciones invertidas".

### 12. OHLCV Technical Analysis: E
`AlexHuc/OHLCV-technical-analysis` · `e44db77e` · 20/01/2026 · sin licencia

- Red que dibuja zonas de soporte sobre imágenes; 437 MB. Quant ya tiene niveles causales.

### 13. Stock-market-chart-pattern-recognition-using-deep-learning: E
`hilmanyusoh/…` · `8c7eb319` · 31/03/2026 · sin licencia

- Cuadernos. Las etiquetas incluyen barras posteriores a la figura y la normalización usa todos los datos: hay fuga de información.

### 14. Alpaca Technical Screener: E
`samchaaa/alpaca_tech_screener` · `d0b48c22` · 27/01/2019 · sin licencia

- Es la coincidencia más probable con ese nombre. Un cuaderno con hombro-cabeza-hombro invertido y una API de datos que ya no existe. El esquema se explica en [un artículo de Alpaca](https://alpaca.markets/learn/algorithmic-trading-chart-pattern-python).

## Repositorios adicionales

| Repositorio y SHA | Licencia | Hallazgo | Clase |
|---|---|---|---|
| `neurotrader888/TechnicalAnalysisAutomation` `da99c20b` | MIT | Hombro-cabeza-hombro, banderas, líneas y armónicos barra a barra, con índice de confirmación. Sin pruebas. 0 cambios en 132 comprobaciones reales | **B** (hombro-cabeza-hombro y líneas), D (banderas) |
| `karidasd/Harmonic-Trading-Lab` `0769884d` | MIT | Armónicos AB=CD y Gartley que separan cuándo ocurre, se confirma y está disponible cada punto. Pensado para divisas | B, opcional |
| `joshyattridge/smart-money-concepts` `1b62fd6c` | MIT | FVG y bloques. Pasa 10 pruebas, pero sus pivotes miran al futuro | D, opcional |
| `GregoryMorse/trendln` `82dcb119` | MIT | 115 pruebas; encontró solo el 12 % de las líneas | E |
| `keithorange/PatternPy` `2b1f29b1` | CC BY-NC-SA | Casi igual al número 7 | E |

## Licencias

- Compatibles con un repositorio público, conservando el aviso: MIT, BSD-2 y BSD-3.
- No utilizables: sin licencia, CC BY-NC-SA y la de pyharmonics.
- GPL-3.0 es legal de usar, pero condiciona la licencia de todo lo que Quant distribuya junto con ese código. No es una revisión jurídica.
