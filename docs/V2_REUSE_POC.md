# Primer incremento experimental — reutilización Quant V2

Autorización OWNER en #6, comentario 8050666869, 24/12/2026. Codex es responsable del desarrollo; esta rama es una contribución inicial de ChatGPT para su continuación. Mantener Quant público, cero nuevas suscripciones, no TradingView de datos, sin operativa real. Baseline main eee8c430; #4/#5 y #7 siguen separados, no alterar ni fusionar sin revisión. Ver plan de evaluación en PR #7.

- POC-V #20: visor con U0, U1 y U2 sobre el motor actual, y las otras cinco vistas pendientes. El detalle por componente está al final. Ver poc/visual/README.md. No resultados de NVDA/AMD reales.
- POC-D #16: implementación independiente inspirada en Talyx de purga por instante de disponibilidad de etiquetas. No modifica walk_forward.py existente ni afirma cierre de AC-04. Reloj global y etiquetas agregadas conservadoramente, empate temporal excluido, test inmaduro separado; pruebas unitarias. Falta conexión a snapshots multi-activo, validación de datos reales, calendario, holdout anidado y protocolo estadístico.
- POC-ML #22/#24: pendiente. Probar sklearn nativo frente a Qlib StaticDataLoader/DatasetH/LinearModel y MLflow local con iguales folds, datos y objetivos. No instalar Qlib en núcleo hasta comprobar dependencia y beneficio. Mantener modelos existentes.

Próximos pasos Codex: revisar PR y CI; ejecutar navegador/benchmark 1000/10000 barras y agregar pruebas de dibujo/replay; lockfile y SBOM; comprobar Alpaca Basic SIP local sin exponer claves, comparando IEX/SIP y explicitando ajuste y reloj; resolver #11/#12 antes de integrar datos; preservar #4/#5 y completar #13; integrar purga con snapshots #16; diseñar POC-ML sin duplicar registro. No cerrar issues por resultados de fixtures. Revisión independiente de licencias, seguridad, ciencia y QA antes de GO de merge. Los workflows son pruebas de candidato, no certificado de rentabilidad. No se fijó ahorro porcentual ni fechas.

No instalar ejecutables upstream, no copiar wheel PyneCore, datasets, secretos ni código de trading. Dependencias externas se aprueban por licencia y evidencia; no se modifica licencia propia ni visibilidad. El algoritmo temporal se escribió de nuevo a partir de la idea examinada en TalyxTerminal d24906df, sin copiar su código ni SDK.

## Registro de reutilización del visor (#20)

Orígenes fijados: OpenTerminalUI `6800518578528e28a1849773d079f7ae5406662a` (MIT) y TalyxTerminal `d24906dfe47a4798a931ce7824e06b8b2844c7d5` (Apache-2.0, con su NOTICE). `poc/visual/vendor-manifest.json` da la ruta de origen y el identificador git de cada archivo: 32 literales y 7 adaptados.

| Componente | Origen | Acción | Pruebas heredadas |
|---|---|---|---|
| Replay (`replay.ts`) | OpenTerminalUI | literal | 8 |
| Agrupador de cuadros (`rafBatcher.ts`) | OpenTerminalUI | literal | 2 |
| Dibujos: catálogo, geometría, controlador, imán, trazo, VWAP y perfil de volumen | TalyxTerminal `modules/chart/frontend/drawings` | literal | 96, con `geometry.test.ts` sin su caso de textos en chino |
| Capa de dibujo, mapa de tiempos y barras | TalyxTerminal `modules/chart/frontend/engine` | literal | 7 |
| Tema, zona horaria, textos, tipos y SDK que piden esos módulos | TalyxTerminal | adaptado al mínimo | cubiertos por las anteriores |
| Lightweight Charts 5.3.0 | npm, Apache-2.0 | dependencia | no aplica |

Cambios frente al primer incremento: Lightweight Charts sube de 5.1.0 a 5.3.0, la versión con la que Talyx prueba su capa de dibujo.

### Descartados

| Componente | Motivo |
|---|---|
| OpenTerminalUI `drawingEngine.ts` | No dibuja ni tiene Fibonacci. Estaba en el primer incremento y sus 7 pruebas pasaban; lo sustituye la capa de Talyx. |
| OpenTerminalUI `patternOverlay.ts` | Presenta el puntaje como porcentaje de confianza y ubica los patrones sin tener en cuenta el zoom. |
| OpenTerminalUI `ChartSyncContext.tsx`, `useChartKeyboard.ts`, `candlePresentation.ts`, `TradingChart` | Atados a React y a su aplicación. Un solo gráfico ya sincroniza sus paneles. |
| TalyxTerminal `drawingsRegression.test.ts`, tema y SDK completos | Dependen de su plataforma. |
| TalyxTerminal, posición y pronóstico | Están en el código copiado, pero no se ofrecen: sugieren operaciones o predicciones sin validar. |

### Rendimiento

Chromium 159 sin pantalla, 4 núcleos a 2,1 GHz, 1440×1000. Son datos generados con velas, volumen y seis series, sin pivotes ni patrones. Mediana y percentil 95, en milisegundos; 16,7 es el máximo de la pantalla a 60 Hz.

| Medida | 1.000 barras | 10.000 barras |
|---|---|---|
| Carga hasta el primer dibujo | 290 | 301 |
| Desplazar | 16,7 / 16,8 | 16,7 / 16,8 |
| Acercar y alejar | 16,7 / 16,7 | 16,7 / 33,3 |
| Paso de replay | 16,5 / 20,6 | 55,4 / 66,0 |
| Memoria tras limpiar | 6,4 MB | 19,7 MB |

Un paso de replay con 10.000 barras cuesta tres cuadros. No se optimizó.
