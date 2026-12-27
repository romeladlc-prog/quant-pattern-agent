# Índice de código reutilizado

Un registro por componente. Cada frente informa en su issue y el coordinador actualiza este índice. El detalle vive junto al código.

- Copias literales: su hash está en [reuse_index.json](reuse_index.json). `python tools/check_reuse.py [REF ...]` falla si alguna cambia sin actualizar el índice.
- Las seis copias registradas se compararon el 27/12/2026 con el repositorio de origen en el SHA indicado y son idénticas.

| Origen y SHA | Licencia | Componente | Método | Destino | Modificaciones | Pruebas | Estado |
|---|---|---|---|---|---|---|---|
| OpenTerminalUI `68005185` | MIT | `drawingEngine.ts`, `replay.ts` | Copia literal | `poc/visual/src/vendor/` (#28) | Ninguna | 3 de frontend y build en CI | En PR #28; el frente visual (#20) continúa en su rama |
| TalyxTerminal `d24906df` | Apache-2.0 | Identidad de tickers y acciones corporativas | Adaptación | `src/data/corporate_actions.py` (#29) | [Detalle](https://github.com/romeladlc-prog/quant-pattern-agent/blob/095e3ba7/third_party/TalyxTerminal/README.md) | 44 nuevas en #29 | En PR #29, sin datos reales |
| TalyxTerminal `d24906df` | Apache-2.0 | Casos de prueba de barras, fuentes y fechas | Adaptación | `tests/test_talyx_adapted.py` (#29) | Contrato de Quant en vez de `talyx_sdk` | Incluidas en las 44 | En PR #29 |
| TalyxTerminal `d24906df` | Apache-2.0 | Purga por disponibilidad de etiquetas | Idea, código propio | `src/validation/point_in_time_splits.py` (#28) | Reescrito | 8 unitarias | En PR #28 |
| TalyxTerminal `d24906df` | Apache-2.0 | Congelación de datos, preprocesado por ventana y cuatro pruebas | Adaptación | `src/validation/` y `tests/` (#31) | [Detalle](https://github.com/romeladlc-prog/quant-pattern-agent/blob/3af9641/docs/VALIDACION_PRONOSTICOS_V2.md), sección 3 | 46 nuevas en #31, según su PR | En PR #31, sin datos reales |
| microsoft/qlib `8a165037` | MIT | Loader, dataset, modelo lineal, rolling y recorder | Dependencia aislada | `poc/ml_qlib/` (#30) | Ninguna en Qlib | 38 locales, según su handoff | **No adoptar**, propuesta sujeta a revisión: iguales predicciones con más código y dependencias |
| microsoft/qlib `8a165037` | MIT | Tres archivos de prueba | Adaptación | `poc/ml_qlib/tests_qlib/test_upstream_adapted.py` (#30) | Panel sintético y SQLite | Incluidas en las 38 | En PR #30 |
| exchange_calendars ≥ 4.13 | Apache-2.0 | Calendario bursátil | Dependencia | `src/data/market_calendar.py` (#29) | No aplica | Incluidas en las 44 | En PR #29 |
| lightweight-charts 5.1.0 | Apache-2.0 | Gráficos | Dependencia | `poc/visual/` (#28) | No aplica | Build en CI | En PR #28 |

Descartado, con su motivo: `bar_grid`, `bar_gaps.py` y `renames.json` de Talyx (acoplamiento a su SDK y datos del proveedor), y `RollingGen` de Qlib (no purga entrenamiento contra validación).

Pendiente: licencias transitivas y SBOM, ahorro frente a desarrollo propio (solo medido en #30) y revisión independiente (#8). Quant no tiene licencia propia; añadirla es decisión del OWNER.
