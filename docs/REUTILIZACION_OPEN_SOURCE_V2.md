# Evaluación preliminar de reutilización de código público — Quant V2

> **Decisión vigente del OWNER — 26/12/2026:** Claude sustituye a Codex como responsable de desarrollo y coordinación técnica de Quant. Véase [registro de decisión](https://github.com/romeladlc-prog/quant-pattern-agent/issues/6#issuecomment-8106969953). Las menciones históricas a Codex en este documento corresponden al plan anterior y no constituyen instrucciones vigentes. Se conserva el GO incremental, repositorio público, alcance, controles y avances existentes. Política propuesta de modelos: Haiku para lectura no crítica; Opus 5.6 para coordinación, desarrollo y revisión compleja, sujeto a disponibilidad y verificación efectiva en Claude Code. Sin nuevas suscripciones.

24/12/2026. OWNER confirma: Codex desarrolla Quant (no Claude); mantener el repositorio público por el momento. No autoriza todavía copiar, instalar o integrar código de terceros. Sin nuevas suscripciones, sin TradingView/MCP de datos, sin operativa real. Investigación de documentación pública y licencias declaradas, no auditoría completa ni prueba ejecutada.

## Candidatos prioritarios

| Proyecto | Licencia declarada | Aprovechamiento candidato | Límite / decisión |
|---|---|---|---|
| [OpenTerminalUI](https://github.com/Hitheshkaranth/OpenTerminalUI) | MIT | Terminal visual, ficha de activo, charting, dibujos, replay, scanner, laboratorio estadístico, riesgo, fundamentales y flujos de investigación | Primera evaluación de frontend para #20; investigar rutas frontend/backend, adaptar a API Quant/Alpaca. No importar trading, credenciales, proveedores ni agentes automáticamente. |
| [TalyxTerminal](https://github.com/TalyxTerminal/TalyxTerminal) | Apache-2.0 | Contratos modulares, gráficos, laboratorio quant, snapshots, simulación walk-forward, mercado, agentes y costos | Candidato alternativo de arquitectura/UX. Documenta Python 3.13 y Windows x64; Quant usa 3.12, evaluar compatibilidad. Sus datos US gratuitos tienen sesgo de supervivencia declarado; no adoptarlos por defecto. |
| [OpenTerminal](https://github.com/ErTasselli/OpenTerminal) | MIT | Next.js/React/TypeScript, Lightweight Charts, watchlist, widgets, heatmap y layouts | Alternativa frontend más acotada; herramientas de dibujo figuran en roadmap; dependencias con avisos documentados, revisar. No reutilizar endpoints reverse-engineered/TradingView ni servidor Node si no aporta. |
| [Microsoft Qlib](https://github.com/microsoft/qlib) | MIT | Dataset/handlers, registro de experimentos, ML y backtest, benchmarks y evaluación | Candidato científico #16–18/#22; usar datos Alpaca y contrato temporal propios. Dataset oficial reportado temporalmente deshabilitado; no depender de él. No sustituir Pattern Engine. |
| [QuantConnect LEAN](https://github.com/QuantConnect/Lean) | Apache-2.0 | Modelos de ejecución, costos, simulador, calendario/acciones corporativas y tests | Referencia o motor aislado a comparar #18; C# + Python, mayor costo de integración. CLI/nube/datasets pueden requerir planes; no asumir gratuitos. No habilitar live. |
| [QuantStats](https://github.com/ranaroussi/quantstats) | Apache-2.0 | Métricas y reportes de retornos, drawdown y riesgo #18/#21 | Validar unidades, frecuencia y supuestos; no confundir métricas por periodo con métricas por operación. |
| [skfolio](https://github.com/skfolio/skfolio) | BSD-3-Clause | Riesgo, covarianza, optimización y validación de cartera #21 | Posterior; no reemplaza inferencia causal/temporal de Quant. |
| [TradingAgents](https://github.com/TauricResearch/TradingAgents) | Apache-2.0 declarada | Orquestación de especialistas, herramientas y fuentes #25 | Evaluar únicamente tras núcleo científico, eliminar ejecución y dependencias de servicios de pago; ningún dictamen LLM equivale a predicción validada. |
| [Lightweight Charts](https://github.com/tradingview/lightweight-charts) | Apache-2.0 + atribución | Motor de gráficos #20 | Biblioteca de visualización, no suscripción ni datos TradingView. |

Otros: [Fincept Terminal](https://github.com/Fincept-Corporation/FinceptTerminal) es referencia visual; licencia con términos adicionales/alternativos y restricciones que requieren revisión especializada, no copiar por ahora. [vectorbt](https://github.com/polakowo/vectorbt) declara Apache-2.0 con Commons Clause (restricción comercial), no tratar como Apache pura; [backtesting.py](https://github.com/kernc/backtesting.py) AGPL-3.0; preferir candidatos permisivos si equivalentes. OpenBB es referencia de conectores, no asumir que su Workspace empresarial es libre.

## Propuesta a Codex: evaluación antes de construir

Prioridad 1: comparar OpenTerminalUI, TalyxTerminal y OpenTerminal para #20, sin introducir tres frontends. Identificar archivos exactos, dependencias transitivas, licencias/NOTICE, commit fijado, estados de pruebas y mantenimiento. Preparar prueba local aislada con fixtures NVDA y AMD: selector global, velas/volumen, zoom, crosshair, dibujo/replay si ya existe, cambio de ticker y capas propias Quant, API FastAPI simulada. Evaluar reutilizar componente, paquete o reimplementar idea; elegir una sola base visual. No copiar datasets, secretos, marcas, assets de terceros ni código sin permiso verificable.

Prioridad 2: Qlib como candidato para pipeline experimental (snapshots, labels maduras, split temporal, recorder y baselines); comparar métricas QuantStats/LEAN en fixtures sintéticos de costos, gaps, drawdown y ausencia de fuga. No insertar modelos preentrenados, pesos, datos comunitarios o señales sin evidencia de licencia y causalidad. Mantener RAW/NORMALIZED, features, GARCH/Kalman/HMM/Markov, Pattern Engine y correcciones #4/#5 como núcleo.

Prioridad 3: TradingAgents y skfolio para fases posteriores; no adelantar IA/ML al cierre de validación real. Las descripciones de README no equivalen a funcionalidad comprobada.

### Criterios para seleccionar un componente
- SPDX y licencia exacta a SHA, NOTICE y atribuciones, compatibilidad de dependencias y licencias de assets/datos; registrar origen y modificaciones.
- Sin nuevas suscripciones; sin llamadas no autorizadas ni autoejecución de órdenes; red/secretos controlados.
- Reutilización compatible con API, Python 3.12 y plataforma local, sin duplicar fuentes de verdad ni romper tests de causalidad.
- Comparar costo total de adaptar y mantener vs construir, con evidencia de prueba y benchmark; no prometer porcentaje de ahorro sin medición.
- Propuesta ADR con opción elegida y descartadas, pruebas, deuda, plan de rollback; revisión independiente antes de importar a rama oficial.

## Licencia del propio Quant
GitHub informa license:null para el repositorio público. Visibilidad pública no concede automáticamente derecho general de copiar/modificar/redistribuir; véase [GitHub Licensing](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository). No añadir una licencia propia sin decisión del OWNER. Conservar licencias de terceros cuando se adopten; analizar por separado derechos de proveedores de datos. Mantener público por ahora no elimina controles de secretos y datos.

Estado: candidatos documentados, sin clonación, ejecución, importación o cambios de código. Validación independiente y prueba de concepto pendientes de autorización de ejecución.

## Evaluación técnica detallada

Véase [EVALUACION_TECNICA_OPEN_SOURCE_V2.md](EVALUACION_TECNICA_OPEN_SOURCE_V2.md): SHAs auditados, rutas y funciones verificadas, limitaciones y tres POCs propuestos a Codex. OpenTerminalUI selectivo para frontend, Talyx como referencia de controles causales y Alpaca SIP, Qlib opcional para ML/experimentos. No se adopta ningún repositorio completo ni se integra código sin GO y pruebas.
