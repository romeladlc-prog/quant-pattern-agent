# Evaluación técnica de reutilización — OpenTerminalUI, TalyxTerminal y Microsoft Qlib

> **Decisión vigente del OWNER — 26/12/2026:** Claude sustituye a Codex como responsable de desarrollo y coordinación técnica de Quant. Véase [registro de decisión](https://github.com/romeladlc-prog/quant-pattern-agent/issues/6#issuecomment-8106969953). Las menciones históricas a Codex en este documento corresponden al plan anterior y no constituyen instrucciones vigentes. Se conserva el GO incremental, repositorio público, alcance, controles y avances existentes. Política propuesta de modelos: Haiku para lectura no crítica; Opus 5.6 para coordinación, desarrollo y revisión compleja, sujeto a disponibilidad y verificación efectiva en Claude Code. Sin nuevas suscripciones.

24/12/2026. Padre #6; PR documental #7; ejecución a cargo de Codex. Quant sigue público por decisión del OWNER. Baseline propio main eee8c4306f2cc66ed3c324da86783553caad29e3. Esta revisión estática examina árboles Git, código, dependencias, tests existentes, licencias, documentación, releases y registros CI accesibles. No se clonaron ni ejecutaron proyectos externos, no se instalaron dependencias, no se usaron claves, no se comprobó rendimiento local ni se importó código. No es GO de implementación. Complementa [investigación preliminar](REUTILIZACION_OPEN_SOURCE_V2.md), [plan maestro](PLAN_MAESTRO_V2.md) y [backlog](BACKLOG_V2.md).

## 1. Dictamen ejecutivo

Reutilización selectiva, no fork integral. OpenTerminalUI es primera opción para extraer componentes web y navegación; TalyxTerminal pasa a ser primera referencia para controles científicos operativos (Alpaca SIP, congelación de datos, maduración de etiquetas, investigación y replay) y alternativa de dibujos avanzados; Qlib es candidato de infraestructura experimental/ML, no reemplazo del motor ni requisito del MVP. No combinar dos shells de terminal ni dos motores de gráfico, no duplicar persistencia ni backtests en producción. Comparar candidatos con una prueba aislada antes de decidir. No estimar porcentaje de ahorro sin medir adaptación, pruebas, licencias y mantenimiento.

| Proyecto | SHA auditado | Licencia raíz declarada | Actividad y evidencia |
|---|---|---|---|
| OpenTerminalUI | 6800518578528e28a1849773d079f7ae5406662a | MIT | 425 estrellas, creado 13/02/2026, push 21/11/2026, release v0.9.0 01/11; CI del SHA exitosa según GitHub, run 44929277746. |
| TalyxTerminal | d24906dfe47a4798a931ce7824e06b8b2844c7d5 | Apache-2.0, NOTICE | 412 estrellas, creado 20/11/2026, release v0.4.0 24/12; Release Installers run 51674611262 exitosa. Proyecto muy joven. |
| Microsoft Qlib | 8a165037314818e6d6b93dc165841e5582063a74 | MIT | 51.399 estrellas, creado 14/08/2020, último push 09/12/2026, release v0.9.8 08/10; workflow de tests declara matriz 3.8–3.12; no se verificó ejecución de test del SHA (runs recientes visibles eran stale, no tests). |

Estrellas y fechas son metadatos, no evidencia de calidad ni de capacidad predictiva. Árboles no truncados: 2077, 1941 y 643 blobs respectivamente (incluyen documentos, imágenes, tests y otros archivos; no líneas de código).

## 2. OpenTerminalUI: extracción del frontend

Fuente fijada: https://github.com/Hitheshkaranth/OpenTerminalUI/tree/6800518578528e28a1849773d079f7ae5406662a . CI: https://github.com/Hitheshkaranth/OpenTerminalUI/actions/runs/44929277746 .

Stack real de frontend/package.json: React 18.3, TypeScript 5.8, Vite 6.4, Lightweight Charts ^5.1, TanStack Query, Zustand, React Router, Recharts, Tailwind; Node >=22.12. CI usa Python 3.11 para backend, Node 22 para frontend, tests backend con cobertura mínima global 45%, build, Vitest y E2E definidos. No migrar el motor Quant de Python 3.12 para adoptar frontend. Vite es candidato de menor fricción que reescribir componentes para Next.js, decisión aún abierta.

| Archivo / ruta exacta | Evidencia | Acción propuesta |
|---|---|---|
| frontend/src/shared/chart/drawingEngine.ts | 1231 líneas, sin imports externos en revisión; schema v3, hit-test, snap OHLC, capas, bloqueo, persistencia serializada, sync plan | EXTRAER selectivamente junto con tests de geometría/persistencia, no API remota. |
| frontend/src/shared/chart/replay.ts | 191 líneas, helpers de velocidad, slice y navegación por fecha/sesión | EXTRAER como utilidad visual. El corte frontend no certifica replay causal de modelos. |
| frontend/src/shared/chart/ChartSyncContext.tsx + rafBatcher.ts | Contexto React y batching de crosshair | ADAPTAR; coordinar también snapshot, ticker, timeframe y unidades. |
| frontend/src/shared/chart/ChartEngine.tsx | 732 líneas, createChart y series; imports de indicadores, tiempo real, tema y sincronización | ADAPTAR como base, eliminar dependencias ajenas; evaluar si wrapper propio más corto. |
| frontend/src/components/chart/TradingChart.tsx | 3110 líneas, createChart, setData/update, crosshair, persistencia API de dibujos, streaming y replay | REFERENCIA y extraer partes únicamente; acoplamiento alto, valores por defecto de mercado IN, no copiar entero sin prueba de aislamiento. |
| frontend/src/shared/chart/patternOverlay.ts | 210 líneas, conversión de detecciones a líneas y etiquetas, hit-test | ADAPTAR salida visual a PatternResult de Quant, no importar detector ajeno ni índices globales frágiles. |
| frontend/src/pages/SecurityHub.tsx y ChartWorkstationPage.tsx | Navegación de ficha de empresa y workspace; consultas API y tabs | REFERENCIA de UX y patrones de layout; ocho páginas Quant son propias y no equivalen a tabs de upstream. |
| frontend/src/components/chart-workstation/ChartPanel.tsx | 693 líneas; alertas, eventos corporativos, fundamentales, perfiles, streaming y store | Referencia; no arrastrar portfolio, trading y APIs que Quant no necesita. |
| frontend/src/services/chartDataService.ts | OHLCV compacto, tiempo ms epoch, token de acceso; contrato no incluye todo available_at/snapshot/adjustment exigido por Quant | REEMPLAZAR con adaptador propio; conversión UTC ms a segundos de Lightweight Charts, claves de cache por contexto completo. |
| backend/adapters/alpaca.py | adaptador HTTP con feed configurable por defecto IEX, ajuste raw por defecto; URL de paper trading presente | REFERENCIA parcial para #10; conservar cliente propio y no importar cliente trading. No demuestra SIP gratis en cuenta OWNER. |

Importante: drawingEngine.ts declara 6 tipos (trendline, ray, hline, vline, rectangle, anchored_vwap); Fibonacci no aparece en ese motor ni en DrawingTools.tsx revisado. No afirmar cobertura integral de dibujos; comprobar implementación restante antes de prometer Fibonacci. Talyx tiene registro explícito de Fibonacci. Tests concretos: frontend/src/__tests__/drawingEngine.test.ts (migración, sync, snap, hit-test, bloqueo), ChartEngine.updateGuard.test.tsx, TradingChart.drawings.test.tsx, TradingChart.realtime.test.tsx, ChartSyncContext.test.tsx, SecurityHub.tabSync.test.tsx. Se observó su existencia y parte del contenido, no se ejecutaron aquí.

**Límite de reutilización**: no copiar autenticación, órdenes, broker, proveedores ni backend completo; evitar JS/Pine de usuario hasta control de seguridad; no activos visuales/marcas ajenas sin licencia. Adaptar dibujo, zoom, velas, crosshair y layouts a identidad Quant. Las pruebas de upstream no garantizan los contratos causales Quant. Prevalecen #11/#15/#20.

## 3. TalyxTerminal: arquitectura y ciencia aplicada

Fuente fijada: https://github.com/TalyxTerminal/TalyxTerminal/tree/d24906dfe47a4798a931ce7824e06b8b2844c7d5 . CI de release: https://github.com/TalyxTerminal/TalyxTerminal/actions/runs/51674611262 .

docs/architecture.md describe shell, host/kernel/SDK, contratos generados y módulos Market, Chart, Quant, Agent, Developer. Cada módulo tiene proceso Python, manifest talyx.module.json y public/contract.json; UI/backend separados, comunicación declarada, recarga y supervisión de procesos. Separación de procesos no es sandbox de seguridad (documentación explícita). Windows x64 con Python 3.13 unificado y uv.lock para win32/3.13, aunque pyproject declara >=3.11; incluye wheel PyneCore cp313 win_amd64 y dependencia PyneCore fijada. No asumir portabilidad a Quant Python 3.12 o Linux. NOTICE declara PyneCore Apache-2.0 y parches; inspeccionar wheel, fuente, licencia y reproducibilidad antes de redistribuir. No copiar binarios.

Módulo Quant: Signal (fórmulas, factores, ML tabular y Python), Allocation, Strategy (órdenes simuladas por barra) y Notebook. Runs congelan código, entorno, parámetros, versiones y dataset; publicación manual de snapshots; cola de recursos y cancelación. Sin ejecución bursátil real según README. La versión actual ejecuta ML nativo (scikit-learn/LightGBM/XGBoost/CatBoost), no depende de wheel Qlib. Esto hace posible separar investigación nativa y evaluar Qlib solo como candidato.

| Archivo | Hallazgo de código | Aplicación en Quant |
|---|---|---|
| modules/market/backend/sources/alpaca.py | default_rpm=200, historia desde 2016 declarada, feed=sip, adjustment=raw, recorte end=min(end,now-15m), paginación, code spans, publish_delay PT15M; autores reportan prueba con clave gratuita | Referencia prioritaria #10/#11. Mantener cliente Alpaca SDK propio, probar disponibilidad del cierre y retraso por barra, cuotas, cobertura y licencias con cuenta OWNER; no tomar comentario de autores como prueba nuestra. |
| modules/quant/native/signal_engine/generators.py L305–389 | build_rolling_splits y assert_no_split_leakage usan tiempos de decisión y liquidación de etiquetas, purgan train/val; WindowPreprocessor ajusta train | Candidato de extracción/adaptación #16; superior al simple split por posición para horizontes solapados. Validar disponibilidad real de etiqueta, NaN/NaT, igualdad de timestamp, etiquetas inmaduras, multi-activo y holdout. |
| modules/quant/backend/freeze_store.py | 1081 líneas; Parquet, SQLite, SHA, filelock; apply_adjustment_factors usa exDate/knownAt y freeze_end | Referencia #11/#12/#24; no copiar política automáticamente: ajustes posteriores dentro del freeze alteran coordenadas pasadas; knownAt ausente se trata como 0 en L145. Exigir dato verificable y snapshot as_of por decisión; tests de split tardío y revisión. |
| modules/quant/backend/project_snapshots.py | captura archivos de proyecto, verifica identidad de origen/destino, limita cantidad/tamaño | Adaptar patrón de manifiesto y hashes para #9/#24, no copiar SDK completo. |
| modules/quant/backend/signal_runs.py | prepare/compute/analyze_signal_lookahead/publish_signal_run y valores Parquet | Referencia para diseño de run reproducible, pruebas de truncación y publicación manual. |
| modules/quant/native/signal_engine/evaluator.py | rank IC/ICIR, long-short, turnover; distingue días predichos, etiquetados y válidos | Adaptar métricas cross-sectional para #17/#22; no sustituye estimando, bootstrap, intervalos ni control de multiplicidad de estudios de patrones. |
| modules/quant/native/strategy_engine/sweep/walk_forward.py | 632 líneas, ventanas anchored/rolling y ejecución OOS con posición continuada, usa motor propio y reglas | Candidato de referencia #18; comparar casos dorados de costos, gaps, ejecuciones, splits y carry-over; no importar todo motor sin benchmark. |
| modules/chart/frontend/drawings/registry.ts | retrocesos y extensiones Fibonacci explícitos, Gann, otros tipos; geometría y tests en drawings/ | Candidato puntual para #20 si OpenTerminalUI no cubre dibujos. Preferir extraer algoritmos y tests a adoptar segundo motor visual. |
| modules/chart/frontend/engine/ChartView.ts, chart/binding*.ts | motor Lightweight Charts, integración con Market y workspace, replay/layout | Alternativa de visor completo solo si el POC OpenTerminalUI falla; dependencias de host/SDK deben contabilizarse. |

Hallazgo clave: Talyx no es simplemente interfaz alternativa; su tratamiento de tiempos y artefactos aborda AC-02/AC-04. Aun así no garantiza ausencia de fuga (p. ej. knownAt faltante, ajustes a escala freeze, alineación por cierre de series derivadas, contratos). Validar casos reales, no sustituir las exigencias de la auditoría Quant. Tests existentes: tests/unit/test_quant_b2_signal.py, test_quant_signal_tabular_ml_hyperparams.py, test_quant_freeze_repair.py, test_quant_b2_strategy_engine.py y módulos chart/frontend/drawings/*.test.ts. No ejecutados aquí.

Recomendación: reaprovechar principios y funciones acotadas, no importar escritorio multiproceso/instalador/host, agentes con ejecución Python ni proveedores de pago. La aplicación joven y cambiante exige fijar SHA y revisar cambios futuros. La arquitectura completa puede ser una alternativa experimental, no ruta crítica.

## 4. Microsoft Qlib: infraestructura científica

Fuente fijada: https://github.com/microsoft/qlib/tree/8a165037314818e6d6b93dc165841e5582063a74 . MIT. Versión publicada v0.9.8; consultar release de seguridad y elegir versión parcheada fijada. Python 3.12 en matriz CI del archivo .github/workflows/test_qlib_from_source.yml; pyproject requiere >=3.8 y MLflow <3.13, setup.py compila extensiones Cython/C++. Compatibilidad declarada no es prueba de instalación Windows local. Distribución pip pyqlib, no confundir QuantLib. Evaluar en entorno separado, lock reproducible y CPU.

| Archivo | Evidencia | Decisión candidata |
|---|---|---|
| qlib/data/dataset/loader.py L230–288 | StaticDataLoader acepta DataFrame y grupos de datos o Parquet; puede leer sin usar proveedor Qlib | Adaptador de DataFrame MultiIndex datetime/instrument desde snapshots Quant, feature y label separados; no convertir todos RAW a formato bin inicialmente. |
| qlib/data/dataset/__init__.py | DatasetH prepara train/valid/test según segmentos; TSDatasetH para series | Usar como wrapper opcional de #22, no asumir purga ni as_of por definir segmentos. |
| qlib/data/dataset/handler.py y processor.py | handlers y procesamiento; ajustar por ventanas de train | Evaluar fit separado, sin normalizar usando test, tratar información faltante con política Quant. |
| qlib/contrib/model/linear.py / gbdt.py | Linear/Ridge/Lasso y LightGBM con interfaz fit/predict; otras familias en contrib/model | Probar primero baseline lineal y después LightGBM; comparar con sklearn nativo con mismo dataset/seed/split. No importar decenas de modelos neuronales. |
| qlib/workflow/task/gen.py | RollingGen, trunc_segments y MultiHorizonGenBase; trunc_days opcional | Referencia; Quant define madurez de etiqueta por disponibilidad, no solo número fijo de días. |
| qlib/workflow/recorder.py | MLflowRecorder con parámetros, métricas, artifacts, runs; load_object trusted=False por defecto en SHA | Candidato de bitácora experimental #24. MLflow local sin servidor externo; manifest de datos, hashes y decisiones propios; no habilitar carga arbitraria de pickle ni YAML no confiable. |
| qlib/workflow/record_temp.py | SignalRecord, SigAnaRecord, PortAnaRecord | Reutilizar ideas de separación predicción/evaluación/portfolio; calibración y causalidad son nuestras. |
| qlib/backtest/exchange.py | deal_price, open_cost/close_cost, fallback a close cuando precio solicitado falta L509–513 | Referencia para #18; política Quant no debe simular fill por fallback no autorizado. Validar mercado EEUU, timing, gaps, costos y faltantes. |
| examples/benchmarks/LightGBM/workflow_config_lightgbm_Alpha158.yaml | csi300, benchmark SH000300, límites/costos y cuenta de mercado chino; split cronológico 2008–2020 | Ejemplo de orquestación, NO copiar universo, fechas, hiperparámetros, costos o resultados. |
| qlib/contrib/data/handler.py L151–152 | etiqueta Alpha158 default Ref(close,-2)/Ref(close,-1)-1 | Retorno cierre futuro t+1 a t+2, NO objetivo Quant de 5/10/20/30 sesiones ni feature. Generar labels propias. |

Qlib aporta mayor madurez histórica, integración MLflow, modelos y benchmarks; no provee interfaz tipo TradingView, reconocimiento de patrones específico, casos similares con inferencia condicionada, ni la validación estadística que Quant requiere. Qlib se orienta a scores/retornos transversales y portfolio; una predicción de score no es probabilidad calibrada. No usar datasets oficiales o de comunidad ni artefactos ajenos sin revisar disponibilidad, licencia y causalidad. Los últimos releases documentan hardening de artefactos y expresiones; no desactivar trusted=False para resolver problemas de instalación. No afirmar seguridad por usar biblioteca.

## 5. Decisión comparada por módulo

| Área | Primera opción | Alternativa / qué conserva Quant |
|---|---|---|
| U0/U1 chart, navegación | OpenTerminalUI selectivo + Lightweight Charts | Talyx dibujos selectivos, misma librería; evitar dos shells |
| U2 laboratorio estadístico | Motor actual + componentes visuales | No sustituir GARCH, HMM, Kalman, entropía, estructura |
| #10–#12 datos | Cliente Alpaca actual + referencia Talyx | Verificar SIP, ajuste, disponibilidad, universo y permisos |
| #16 etiquetas y splits | Contrato Quant + algoritmo Talyx como candidato | Qlib RollingGen como comparación |
| #17/U3 estudios históricos similares | Propio | Talyx/Qlib métricas de referencia, no reemplazo de inferencia |
| #18 simulación | Una comparación aislada Talyx/Qlib y baseline sencillo propio | No adoptar motor sin casos dorados y ajuste EEUU |
| #22 ML | sklearn nativo baseline; Qlib opcional si reduce trabajo | Talyx referencia de split y pipeline, no frameworks duplicados |
| #24 experimentos | MLflow local directo o Qlib Recorder; elegir uno | Talyx freeze/manifest y bitácora inmutable propia |
| U4/U5/U6 riesgo, intermercado, macro | Quant y fuentes gratuitas verificadas | Reutilizar métricas/visualizaciones si paridad |
| U7 IA | Posterior; interfaz y contratos propios | No copiar agentes con permisos/órdenes o costos |

Mantener Python 3.12 y una sola API/snapshot en primera etapa. No adquirir TradingView, Qlib no requiere servicio de Microsoft, Talyx no requiere suscripción por código propio; licencias de datos y dependencias son separadas. No prometer costo operativo cero ni ahorro en porcentaje sin benchmark.

## 6. Tres pruebas de concepto propuestas a Codex (sin integración definitiva)

POC-V (#20): aislar OpenTerminalUI chart con fixtures NVDA/AMD 1000 y 10000 barras, dibujo y persistencia local, crosshair, zoom/pan, cambio de activo y timeframe, replay, overlay Kalman y patrón de Quant. Probar out-of-order y respuesta vieja al cambiar ticker, ms vs s y DST; replay debe filtrar todas las capas y API por decision_at, no solo recortar velas. Dibujar Fibonacci desde algoritmo compatible o marcar brecha. Comparar con wrapper mínimo Lightweight Charts desde cero y, si falla aislamiento, Talyx chart en prueba separada. Medir dependencias directas/transitivas, archivos importados/adaptados, tiempo de montaje/desarrollo/QA, RAM, arranque y fluidez, no fijar SLA sin medición. Prohibir network durante fixtures; conservar tests de upstream y agregar propios; ocho rutas con placeholders honestos, no copiar marcas.

POC-D (#10–#12/#16/#24): con datos sintéticos multiactivo primero, implementar contrato decision_at, available_at, label_available_at, freeze/hash y splits; comparar Talyx build_rolling_splits con regla propia. Casos: etiqueta 20 sesiones solapada, madurez tardía, activo con fecha faltante, evento con same timestamp (orden explícito), split/dividendo posterior, cierre temprano, semana parcial, retraso SIP y NaT. Criterio duro: cero fuga y cero datos futuros, resultado repetible; no aceptar conocida al cierre si no disponible. Después, solo con autorización de datos y clave local, smoke test Basic SIP vs IEX con fechas antiguas, registros sanitizados. Mantener PR #4/#5 y validar real según #13.

POC-ML (#22/#24): dataset común point-in-time con features Quant y etiquetas propias ya maduras; usar DataFrame/Parquet de fixtures, comparar Ridge/logística sklearn con Qlib DatasetH/StaticDataLoader + LinearModel y LightGBM si procede; mismos folds purgados, semillas, métricas, objetivos y costos. Registro local MLflow (directo vs wrapper Qlib, no ambos para operación), manifest con SHA/feed/fechas/data/config/model/split; reconstruir predicción y métricas. Comparar instalación/lock, RAM, tiempo, complejidad y paridad (tolerancia acordada según estimador); test de futuro y reproducibilidad, retener holdout, no optimizar con prueba final. POC de infraestructura no afirma rendimiento real.

**Regla de decisión:** adoptar solo si licencia y seguridad aprobadas, tests propios pasan, causalidad intacta, costo recurrente no aumenta y ahorro neto medido (incluida adaptación, QA y mantenimiento) frente a implementación mínima. Si no, referencia conceptual o desarrollo propio. Conservar ficha de cada componente con SHA, origen, archivos, dependencias y NOTICE. No ejecutar scripts ni instaladores upstream no auditados, no importar binarios, pickle, código de usuario o claves. Usar entorno aislado y sin secretos durante pruebas. Codex debe guardar evidencias, resultados positivos/negativos y recomendación go/no-go por candidato; no fusionar integración sin revisión.

## 7. Licencias y gobernanza

MIT exige conservar aviso de copyright y permiso en copias o porciones sustanciales. Apache-2.0 exige licencia, avisos, cambios identificados y NOTICE cuando corresponda; atribución específica de Lightweight Charts según su documentación. Licencia raíz no cubre necesariamente datasets, marcas, binarios, assets o dependencias. Quant sigue público y la metadata de GitHub no identifica licencia propia; no seleccionar licencia por cuenta propia. Proponer expediente de terceros (ruta, upstream SHA, licencia, avisos, modificaciones, SBOM y verificación de redistribución) en #8. Sin permiso verificable, solo referencia; no copiar datos. Ningún hallazgo cerrado por la revisión. Las decisiones de adopción y POCs requieren ratificación/GO. No alterar main ni #4/#5.

Referencias públicas adicionales: https://github.com/Hitheshkaranth/OpenTerminalUI/blob/main/LICENSE ; https://github.com/TalyxTerminal/TalyxTerminal/blob/main/docs/architecture.md ; https://github.com/TalyxTerminal/TalyxTerminal/blob/main/NOTICE ; https://github.com/microsoft/qlib/releases ; https://github.com/microsoft/qlib/blob/main/docs/component/workflow.rst ; https://tradingview.github.io/lightweight-charts/docs . Los SHAs fijados arriba son fuente de los archivos inspeccionados, no ramas móviles.
