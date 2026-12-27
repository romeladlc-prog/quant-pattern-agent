# Índice de código reutilizado

Un registro por componente. Cada frente informa en su issue y el coordinador actualiza este índice. El detalle vive junto al código.

- Copias literales: su hash está en [reuse_index.json](reuse_index.json). `python tools/check_reuse.py [REF ...]` corre en la CI y falla si una copia cambia o si falta donde se usa (`needed_by`). También lee el manifiesto del visor.
- El visor (#33) lleva su propio manifiesto, `poc/visual/vendor-manifest.json`, y lo verifica en CI. Se comprobó aparte contra el origen: 32 archivos literales y 7 adaptados, como declara.
- Las copias registradas aquí y las del visor se compararon el 27/12/2026 con el repositorio de origen en el SHA indicado y son idénticas.

| Origen y SHA | Licencia | Componente | Método | Destino | Modificaciones | Pruebas | Estado |
|---|---|---|---|---|---|---|---|
| OpenTerminalUI `68005185` | MIT | `rafBatcher.ts`, `replay.ts` y sus pruebas | Copia literal | `poc/visual/src/vendor/openterminalui/` (#33) | Ninguna | 10 heredadas | En main, desde #33 |
| TalyxTerminal `d24906df` | Apache-2.0 | Dibujos, Fibonacci, imán, VWAP, perfil de volumen, capa de dibujo y mapa de tiempos | Copia literal, con 7 archivos adaptados | `poc/visual/src/vendor/talyx/` (#33) | Tema, zona horaria, textos, SDK y una prueba de geometría | 103 heredadas | En main, desde #33 |
| TalyxTerminal `d24906df` | Apache-2.0 | Identidad de tickers y acciones corporativas | Adaptación | `src/data/corporate_actions.py` (#29) | [Detalle](https://github.com/romeladlc-prog/quant-pattern-agent/blob/095e3ba7/third_party/TalyxTerminal/README.md) | 44 nuevas en `095e3ba`; más en `246ebbc` | En main, desde #29; splits contrastados con datos reales |
| TalyxTerminal `d24906df` | Apache-2.0 | Casos de prueba de barras, fuentes y fechas | Adaptación | `tests/test_talyx_adapted.py` (#29) | Contrato de Quant en vez de `talyx_sdk` | Incluidas en las 44 | En main, desde #29 |
| TalyxTerminal `d24906df` | Apache-2.0 | Purga por disponibilidad de etiquetas | Idea, código propio | `src/validation/point_in_time_splits.py` (#28) | Reescrito | 8 unitarias | En main, desde #28 |
| TalyxTerminal `d24906df` | Apache-2.0 | Congelación de datos, preprocesado por ventana y cuatro pruebas | Adaptación | `src/validation/` y `tests/` (#31) | [Detalle](https://github.com/romeladlc-prog/quant-pattern-agent/blob/3af9641/docs/VALIDACION_PRONOSTICOS_V2.md), sección 3 | 46 nuevas en #31, según su PR | En main, desde #31 |
| microsoft/qlib `8a165037` | MIT | Loader, dataset, modelo lineal, rolling y recorder | Dependencia aislada | `poc/ml_qlib/` (#30) | Ninguna en Qlib | 38, repetidas por la auditoría | **No adoptar**, propuesta sujeta a revisión: iguales predicciones con más código y dependencias |
| microsoft/qlib `8a165037` | MIT | Tres archivos de prueba | Adaptación | `poc/ml_qlib/tests_qlib/test_upstream_adapted.py` (#30) | Panel sintético y SQLite | Incluidas en las 38 | En main, desde #30 |
| exchange_calendars ≥ 4.13 | Apache-2.0 | Calendario bursátil | Dependencia | `src/data/market_calendar.py` (#29) | No aplica | Incluidas en las 44 | En main, desde #29 |
| lightweight-charts 5.3.0 | Apache-2.0 | Gráficos | Dependencia | `poc/visual/` (#28) | No aplica | Build en CI | En main, desde #33 |

## Candidatos propuestos, sin adoptar

Motor chartista, PR #37 (`a4639fb`). No hay código copiado ni dependencias nuevas. La auditoría (#8) lo da por conforme como propuesta; espera la decisión de Romel. Datos informados por el autor; el detalle y los descartes están en `docs/chartismo/` de ese PR.

| Origen y versión | Licencia | Uso propuesto |
|---|---|---|
| TA-Lib 0.8.4 | BSD | Dependencia opcional para velas |
| neurotrader888/TechnicalAnalysisAutomation `da99c20b` | MIT | Adaptar reglas |
| sroehling/ChartPatternRecognitionLib `d9bd25c0` | MIT | Portar reglas |

## Descartes y pendientes

Descartado, con su motivo: `drawingEngine.ts` de OpenTerminalUI, que traía #28 (no dibuja ni tiene Fibonacci); `bar_grid`, `bar_gaps.py` y `renames.json` de Talyx (acoplamiento a su SDK y datos del proveedor), y `RollingGen` de Qlib (no purga entrenamiento contra validación).

Pendiente: licencias transitivas del lado Python y su SBOM (el de la interfaz ya lo genera la CI de #33), ahorro frente a desarrollo propio (solo medido en #30) y cierre de los hallazgos de la auditoría (#8). Quant no tiene licencia propia; añadirla es decisión del OWNER.
