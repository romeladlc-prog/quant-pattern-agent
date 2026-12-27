# QUANT V2.0 — Plan maestro científico y tecnológico

> **Decisión vigente del OWNER — 26/12/2026:** Claude sustituye a Codex como responsable de desarrollo y coordinación técnica de Quant. Véase [registro de decisión](https://github.com/romeladlc-prog/quant-pattern-agent/issues/6#issuecomment-8106969953). Las menciones históricas a Codex en este documento corresponden al plan anterior y no constituyen instrucciones vigentes. Se conserva el GO incremental, repositorio público, alcance, controles y avances existentes. Política propuesta de modelos: Haiku para lectura no crítica; Opus 5.6 para coordinación, desarrollo y revisión compleja, sujeto a disponibilidad y verificación efectiva en Claude Code. Sin nuevas suscripciones.

Fecha: 2026-12-24. Registro de dirección: [issue #6](https://github.com/romeladlc-prog/quant-pattern-agent/issues/6). Línea base: main eee8c4306f2cc66ed3c324da86783553caad29e3. Estado: planificación documental; no implica autorización de desarrollo, merge, despliegue, gasto ni operativa. El roadmap original conserva su numeración e historial. Los criterios técnicos nuevos son propuestas de diseño hasta revisión y aprobación específica.

> **Revisión crítica del 24/12/2026:** [Auditoría científica y técnica V2](AUDITORIA_CIENTIFICA_V2.md). Dictamen documental conforme con observaciones; 4 hallazgos críticos, 6 altos y 3 medios pendientes. El anexo propone criterios y entregas incrementales, sujetos a ratificación y revisión independiente; no supone cierre de hallazgos ni GO de implementación.

**Decisión posterior del OWNER (24/12/2026):** Codex es el desarrollador de Quant, no Claude; el repositorio se mantiene público por ahora. Esta decisión resuelve la elección actual de visibilidad, no la auditoría de seguridad/licencias ni la revisión independiente. Antes de desarrollar, evaluar [reutilización de código público](REUTILIZACION_OPEN_SOURCE_V2.md), priorizando licencias permisivas y preservando el núcleo Quant. No se autoriza importación automática ni gastos.

## 1. Decisiones de dirección

| ID | Decisión de alcance |
|---|---|
| D-V2-01 | Evolucionar el repositorio Quant existente y conservar sus capas matemáticas, contratos, pruebas y decisiones justificadas; no duplicar el producto. |
| D-V2-02 | Hacer de estadística, econometría, inferencia y ciencia de datos el núcleo del sistema; IA interpreta evidencia, no sustituye cálculos ni inventa datos. |
| D-V2-03 | No contratar TradingView ni su MCP. Alpaca Basic como fuente inicial de precios; complementar con fuentes públicas gratuitas si se verifica licencia y disponibilidad. Cero nuevas suscripciones sin autorización. |
| D-V2-04 | Visor propio, calidad visual similar a TradingView, sin copiar marca ni depender de su servicio de datos. |
| D-V2-05 | Seleccionar un activo una vez y navegar por resumen más siete páginas especializadas: ocho pantallas sincronizadas. |
| D-V2-06 | Dos espacios de trabajo: inteligencia de mercado (scanner, comparación, alertas) e inteligencia de activo (ficha completa). |
| D-V2-07 | Documentar antes de ejecutar. Preservar avances y evitar reiniciar o renumerar las fases existentes. |

Los valores y gráficos de las conversaciones de diseño eran ficticios; no son resultados de NVIDIA ni de Quant. Los detalles de tecnologías, tamaños de universo, modelos, umbrales, equipos y protocolos abajo son propuestas a validar, no resultados ni autorizaciones específicas. Se propone uso local de investigación y simulación, sin órdenes reales ni conexión operativa a un bróker, aunque Alpaca sea proveedor de datos.

## 2. Inventario, reutilización y bloqueantes

| Capa original | Reutilización | Estado y limitación |
|---|---|---|
| F1 Data Layer, src/data/alpaca_client.py | RAW sin transformar, NORMALIZED UTC, feed, OHLCV y agregaciones | Implementada; IEX predeterminado; verificar SIP histórico, ajustes corporativos, calendario, completitud y revisiones. |
| F2 app.py | Visor Streamlit existente como diagnóstico y referencia de paridad | No es scanner ni visor profesional. |
| F3 statistical_features.py | 15 features: retornos, z-score, momentum, RV20, skew, kurtosis, drawdown, autocorrelación, pendiente | Causales; ADF, Ljung-Box y Jarque-Bera de muestra completa son solo diagnósticos. |
| F4 y F4.1 src/models y src/validation | AutoReg/ARIMA benchmarks, GARCH/EGARCH/GJR, HAR-RV, Kalman, HMM, Markov, PELT, Hurst y entropías; walk-forward | Reutilizar model_status; decisiones de volatilidad y régimen provisionales; 8 fechas por activo, 5 activos sesgados a tecnología. |
| F5 src/context | VIX, crédito, tasas, liquidez, breadth, noticias, available_at | Breadth de 10 acciones, no todo Nasdaq; macro revisada no apta para histórico; noticias de baja cobertura. |
| F6 y F6.1 src/structure | Pivots confirmados, HH/HL/LH/LL, niveles as-of, breakout/fake, compresión, gaps, aceleración, RS | Tests sin red; gaps IEX ruidosos, no elevar su peso; semana parcial excluida. |
| F7 src/patterns | Frame causal, 7 familias de patrones, estados, evidencias a favor/en contra, score por componente, resultados por barra y tabla de episodios | 88 tests reportados en main y validación sintética; validación real no superada según PR #4. |
| F8–13 | Backtesting, ML supervisado, Ensemble, Knowledge Layer/Obsidian, Agent, Scanner/Alerts | Pendientes según ROADMAP.md. |

**Trabajo remoto que debe preservarse:**
- [PR #4](https://github.com/romeladlc-prog/quant-pattern-agent/pull/4), rama claude/project-thread-ayoykg, cabeza 875b66b3948bcad33986c68a286bc7914b59ba18: F7.1; fallo real de invariancia por prefijo (ARM 1Day). Causas reportadas: esquema MTF dependiente de disponibilidad futura, HMM multihilo no reproducible y estado macro dependiente de filas futuras. Correcciones, 108 tests y 4/4 sintético reportados; validación real pendiente. No fusionar antes de ella.
- [PR #5](https://github.com/romeladlc-prog/quant-pattern-agent/pull/5), rama claude/phase4-1-regime-revalidation, cabeza 5f89ac63be81220e9947cd6868e0223dfdac3c0e: F4.1-R apilado sobre #4; revalidación estricta HMM2/Markov2, 116 tests y 90/90 ventanas reproducibles sintéticas reportadas; sin resultados reales. Mantener orden de integración y no duplicar cambios.
- Reportes históricos main: AutoReg y ARIMA superaron retorno cero solo en 2/5 activos; GARCH RMSE 0.00490, EGARCH 0.00506, HAR-RV 0.00806, con objetivo RV20 solapado. No confundir ranking técnico con ventaja financiera. Kalman local level más estable; HMM2/Markov2 descriptivos; HMM3/Markov3 experimentales.
- Revisar la fuga pequeña del filtro fijo ARCH fuera de Pattern Engine; el audit walk-forward calcula el forecast desde el entrenamiento, por lo que cada camino se debe auditar por separado. Unificar metadatos con las advertencias de convergencia de #4/#5. No promover modelos sin evidencia.
- No se han vuelto a ejecutar pruebas ni consultas Alpaca en esta revisión documental; los números anteriores proceden del repositorio y PRs, no de ejecuciones nuevas.

## 3. Arquitectura objetivo y contratos

Flujo: fuentes autorizadas -> RAW inmutable -> NORMALIZED y metadatos -> features y contextos point-in-time -> modelos científicos -> Pattern Engine -> estudios de eventos / backtesting -> ML y distribuciones validadas -> servicios de consulta -> visor, scanner y agentes. Los módulos de riesgo y Centinela controlan calidad y publicación. La IA no calcula indicadores críticos ni modifica modelos en producción por sí sola.

Propuesta tecnológica local: Python 3.12 y bibliotecas existentes; DuckDB/Parquet para históricos, particiones por fuente/feed/activo/fecha; PostgreSQL local solo si se justifica para usuarios, bitácora o concurrencia. FastAPI con contratos versionados, React/Next.js y Lightweight Charts (biblioteca libre con requisitos de licencia/atribución a verificar), Docker opcional; Streamlit sigue como diagnóstico. Elegir una sola fuente de verdad por dato, no duplicar persistencia sin justificación. No exigir GPU, APIs IA pagadas ni nube.

Contrato mínimo de barras: símbolo e identificador estable, mercado, moneda, feed, timeframe, sesión, timestamp UTC, open_time/close_time, available_at, OHLCV, is_complete, adjustment, fuente, downloaded_at, versión de datos, hash. Diferenciar ausencia de datos, barra parcial, sin negociación y error del proveedor. RAW nunca se reescribe; revisiones explícitas con linaje. Respetar calendarios de negociación, feriados, cierres tempranos, DST, splits, dividendos y cambios de símbolo; retorno total y precios de ejecución son conceptos separados. No mezclar IEX/SIP ni imputar precios sin política explícita.

Datos de contexto: observation_date, release_date, available_at, vintage, units, fuente, calidad y versión. Usar únicamente lo conocido al instante de análisis; incorporar retraso de datos SIP y procesamiento en ejecución histórica. Cierres de barra y disponibilidad del proveedor no son iguales. Contratos de salidas: as_of, input_version, model_version, experiment_id, timeframe, estado (observado/descriptivo/experimental/validado/no evaluable), cobertura, alertas y evidencia rastreable. Para UI y agentes exponer una API compartida; nunca cálculos duplicados inconsistentes.

## 4. Datos y presupuesto

| Fuente | Alcance previsto | Restricción |
|---|---|---|
| Alpaca Basic | Acciones/ETFs EEUU, barras OHLCV, noticias según plan | Verificar con credenciales locales acceso SIP histórico con end al menos 15 min anterior y cuotas, derechos y profundidad; IEX como comparación, no sustitución silenciosa. |
| FRED/ALFRED | DGS2, DGS10, curva, SOFR, Fed, reservas, TGA, RRP, crédito; ampliar inflación/empleo | Usar vintages para backtesting y fechas de publicación; si faltan, excluir historial revisado. |
| Cboe | VIX histórico público | No asumir futuros VIX, put/call ni opciones completas gratuitas. |
| SEC EDGAR | 10-K/10-Q, XBRL, ingresos, márgenes, deuda, flujo de caja | Respetar fair access y fecha de filing; normalizar unidades y periodos; cobertura por activo. |
| ETFs de referencia | SPY, QQQ, IWM, sectores, TLT/IEF, HYG, GLD, etc. | Son proxies, no cotizaciones directas de índices, bonos o materias primas. |

No TradingView MCP ni suscripción. Validar términos de uso de cada fuente, permisos de almacenamiento, límites y no redistribución. No subir RAW, CSV con datos licenciados, claves o carteras a GitHub público. No se ha comprobado la cuenta concreta de Alpaca. Costo objetivo US$0 de nuevas suscripciones, excluyendo electricidad, internet y suscripciones existentes. Cualquier servicio de pago o API IA nueva requiere autorización; IA opcional bajo demanda, caché de informes propios según licencia y límites. Los cálculos principales deben funcionar sin IA.

Universo piloto propuesto 30–50 acciones/ETFs de varios sectores, ampliable a 100–200 si calidad, permisos y rendimiento lo permiten; histórico hasta máximo disponible fiable, aspiración 8–10 años, no garantía. Diario principal, semanal superior, 1H/4H contexto; 15Min como insumo intradía cuando disponible. Horizontes de 5, 10, 20 y 30 sesiones. Usar universo definido por fecha si es posible, activos retirados y cambios de identificador, o declarar sesgo de supervivencia y limitar conclusiones. Comparar IEX y SIP en misma ventana para OHLCV, ATR, gaps, pivots y eventos; no cambiar feed predeterminado sin evidencia y decisión. Guardar manifiesto de datos, cobertura y resultados agregados no sensibles.

## 5. Protocolo científico obligatorio propuesto

### 5.1 Auditoría y validación
Reproducir baseline con versiones de dependencias fijadas, semilla, configuración, SHA, ambiente y manifiesto de datos. Preservar registros antiguos como legacy. Ejecutar F7.1 y F4.1-R real con credenciales locales; resolver causalidad antes de integrar. Repetir validaciones F1,3,4,4.1,5,6.1,7 cuando cambie feed o metodología. Tests de prefijo por múltiples cortes, esquema estable, calendario, latencia, disponibilidad de vintages, cambios corporativos, no convergencia, errores, ausencias y calidad. No ocultar excepciones ni relajar tolerancias para obtener verde. Ampliar folds y activos, reportar N, fechas y cobertura. No permitir que el holdout determine hiperparámetros.

### 5.2 Estudios de eventos antes de estrategias (F8-A)
Un evento tiene timestamp de detección/confirmación, información conocida entonces, score y evidencias de ese instante, identificador de episodio y horizonte. No usar score_max, estado final, evidencias finales ni fecha de invalidación futura como features al detectar. Tabla de episodios final sirve para análisis retrospectivo y resultados; para features usar PatternResult por barra y snapshots inmutables. Episodios abiertos y ventanas inmaduras: censurar/etiquetar, no contar como fallos ni éxitos. Distinguir candidato vs confirmado; medir valor incremental de cada paso.
Definir retornos futuros R(t,h)=P(t+h)/P(t)-1, y exceso sobre benchmark consistente (o retorno ajustado por factores), eventos positivos, cuantiles, MFE/MAE con convención definida. Comparar con grupo sin patrón comparable en fecha, sector, volatilidad y régimen, además de baseline incondicional. No confundir asociación con causalidad. Intervalos por bootstrap de bloques y dependencia entre activos/fechas; tamaños de efecto y N efectivo; corrección por hipótesis múltiples (FDR o control familiar apropiado a dependencia); no promover muestras escasas. Analizar score por bins, régimen y horizonte; sensibilidad a parámetros; registrar resultados nulos.
Casos similares: features conocidas al as_of, escalado ajustado en train, distancia/vecinos como baseline; seleccionar únicamente casos cuyo horizonte ya maduró a esa fecha. Mostrar criterios, fecha, tamaño efectivo, similitud, resultados y referencia. No elegir casos mirando retornos futuros.

### 5.3 Backtesting de estrategias (F8-B)
Separar estudio estadístico de simulación operable. Congelar reglas, horizonte, entrada en siguiente precio ejecutable tras disponibilidad, salida, costos, spread, slippage, gaps, liquidez, universo point-in-time, eventos simultáneos, restricciones y capital. No ejecutar al cierre que acaba de conocerse. Evitar suponer orden intrabar de stop/objetivo cuando OHLC no lo identifica: regla conservadora o datos más granulares. Comparar buy-and-hold/benchmark y reglas ingenuas, bruto y neto. Retorno, distribución, drawdown, Sharpe/Sortino con supuestos, turnover, exposición, concentración y sensibilidad a costos. Simulaciones sin dinero real.
Walk-forward expansivo/rolling con bloques cronológicos y separación de horizontes solapados: eliminar entrenamiento con etiquetas que invadan test, embargo cuando corresponda; ajuste de imputación, escalado, selección y calibración dentro de train/validación. Ejemplo 60/20/20 como candidato, no fijo; reservar prueba final intocable. Registrar todas las variantes, incluidas fallidas; Deflated Sharpe Ratio/PBO solo cuando supuestos y número de estrategias lo permitan. Validar prospectivamente en paper/replay antes de cualquier afirmación de desempeño.

### 5.4 Volatilidad y regímenes
Conservar GARCH, EGARCH, GJR-GARCH, HAR-RV, Kalman, HMM2/Markov2 como candidatos según model_status. Distinguir RV20(t+1) con 19 retornos conocidos de volatilidad totalmente futura sqrt(sum de r(t+j)^2, j=1..h). Evaluar h=1,5,10,20, comparable en unidades; RMSE/MAE, QLIKE, cobertura y persistencia/EWMA como baselines. HAR-RV canónico de RV diaria intradía si calidad suficiente, sin confundirlo con media de RV20. Incluir Student-t si aporta. Revalidar GARCH causal, no convergencia y residuos. HMM/Markov: estados filtrados, no suavizados; etiquetar descriptivamente por volatilidad y otras características, estabilidad entre ventanas/semillas, acuerdo entre modelos y transición. No inferir bull/bear de etiquetas arbitrarias. PELT retrospectivo separado de detección online con latencia; Hurst y entropías descriptivas, nunca señales independientes.

### 5.5 Distribuciones y probabilidad
Separar cinco salidas: convergencia (heurística), probabilidad de evento definido, retorno esperado, riesgo y calidad estadística. Preservar score base estructura 30%, momentum 25%, volatilidad 20%, régimen 15%, contexto 10%; evidencia faltante no equivale a cero. Registrar cobertura del score y evitar comparaciones engañosas con distinta evidencia. No convertir 0.78 en probabilidad de 78%. Calibrar solo con validación independiente temporal y suficientes casos; Brier, log-loss, fiabilidad, frecuencia base, intervalos y calibración por régimen cuando haya muestra. Mostrar P10/P50/P90 y bandas predictivas, no prometer precio. Diferenciar probabilidad terminal de tocar barrera antes del horizonte; no dar precisión falsa. Métodos: distribución empírica, bootstrap por bloques, regresión cuantílica, Monte Carlo GARCH/Student-t, Bayes con priors documentados y EVT experimental. Comparar cobertura empírica, pinball loss y scoring de distribución; simular colas y estrés. Si no validado, pantalla en estado experimental o no disponible.

### 5.6 Ciencia de datos transversal y macro
Retornos alineados por sesión y disponibilidad; Pearson/Spearman móviles (20/60/120), beta rolling, fuerza relativa sector/benchmark, PCA y agrupamiento con fit en train, factores comunes e idiosincráticos. Cointegración solo con diagnóstico de integración/estabilidad, no correlaciones de niveles espurias. Investigar lead/lag, regresiones regulares, VAR, Granger (precedencia predictiva, no causalidad económica), proyecciones locales, cambios de régimen, interacción tasas/liquidez/crédito y sector. Documentar supuestos, rezagos, endogeneidad, múltiple testing y robustez. Mantener fundamentals por fecha de publicación; PER, ingresos, márgenes, deuda, FCF y ratios con denominadores válidos; N/A cuando no proceda. Amplitud histórica y sectorial sin afirmar representación completa si universo fijo.

### 5.7 ML y ensemble (F9/F10)
Frecuencia base, cero retorno, regresión lineal/logística -> Ridge/Lasso/Elastic Net -> Random Forest/gradient boosting (XGBoost/LightGBM candidatos si necesidad y costo lo permiten). Redes profundas solo experimental posterior. Objetivos separados de clasificación, regresión, cuantiles y volatilidad. Comparación OOS vs baselines, ablación por familia (features, patrones, macro, régimen, intermercado), estabilidad, importancia de variables OOS y explicaciones no causales. Ensemble con pesos aprendidos solo dentro de train/validación y comparación con promedio simple; no imponer complejidad. Versionar modelo, parámetros, transformaciones y cobertura; degradación y rollback. No promover modelo por tasa de acierto aislada.

### 5.8 Riesgo y monitoreo
VaR y Expected Shortfall con horizonte y nivel explícitos, drawdown, beta, concentración, escenarios de estrés, correlación, liquidez y colas. Evaluar cobertura de VaR, excedencias y estabilidad; riesgo no equivale a pérdida máxima. Si se desarrolla cartera, simulación y restricciones explícitas; opciones posterior según cobertura de cadenas, strikes, vencimientos, primas, IV y griegas (modelo y supuestos), sin presentar feed indicativo como precios ejecutables. Centinela detecta datos incompletos/obsoletos, fuga, fallos de ajuste, drift y deterioro, bloquea publicación de predicciones no aptas. Bitácora inmutable de hipótesis registradas antes de resultados; maduración, score real, revisión, versión y cambio aprobado. No auto-modificar modelos ni ejecutar transacciones.

## 6. Experiencia del usuario: inteligencia del activo

Selector global por símbolo/nombre, watchlist, activo persistente al navegar, contexto de timeframe, sesión, fecha as_of, feed y ajuste compartido. Distinción visible entre histórico observado, estimaciones descriptivas, simulaciones y modelos validados. Mostrar estado de calidad, fuente y fecha de actualización; no rellenar datos faltantes con valores ficticios. Cambio de ticker invalida consultas antiguas para evitar contaminación. Deep links por ticker y pantalla; conservar configuración del gráfico por activo y preferencias del usuario. Rutas indicativas, por decidir en arquitectura.

| ID / pantalla | Contenido requerido | Base existente / brecha |
|---|---|---|
| U0 Resumen general | Cabecera ticker/nombre, precio disponible y variación, OHLCV, fecha/feed/estado; gráfico principal con capas toggles, estructura semanal/diaria/4H, régimen, fuerza relativa, liquidez, resumen de patrón con evidencia, acceso a las demás páginas; escenarios solo si aptos | F1–7 + visor nuevo |
| U1 Estructuras y patrones | Velas, pivots conocidos, HH/HL/LH/LL, soportes/resistencias as-of, rupturas/falsas rupturas, divergencias, agotamiento, reversión, continuación, transición; estado, fecha, condición de confirmación/invalidez, evidencias favor/contra, desglose por componente y cobertura, MTF | F6–7, pendiente revalidación |
| U2 Laboratorio estadístico | Histogramas de retornos y referencia normal, cuantiles, skew, kurtosis, z-score, momentum, autocorrelación, Hurst/entropía; Kalman, GARCH y alternativas, HMM/Markov y PELT; unidades, ventanas y limitaciones | F3–4.1, ampliar validación |
| U3 Históricos similares | Casos del mismo activo y comparables, similitud, filtros de régimen, fecha, tamaño efectivo, retorno mediano/media, cuantiles, frecuencia de evento, intervalos, exceso vs benchmark, trayectoria 5/10/20/30 sesiones, lista de eventos y trazabilidad | F8-A pendiente |
| U4 Probabilidades y escenarios | Banda P10/P50/P90 (otras bandas explícitas), horizonte seleccionable, simulación de objetivos terminales y barreras separadas, distribución de retornos, volatilidad, MFE/MAE, VaR/ES, drawdown, supuestos y calibración; riesgo integrado y opciones futuras solo si datos | F8/9 y riesgo pendiente |
| U5 Relaciones intermercado | Correlación móvil, heatmap, comparación normalizada, fuerza relativa vs sector/mercado, beta, factores, PCA, referencias y cambios de correlación | F5/6 parcial, ampliar |
| U6 Macro y fundamentales | VIX, tasas 2/10 años, curva, Fed, liquidez, spreads, sector; sensibilidad macro, fecha de publicación; ingresos, márgenes, deuda, FCF, valoración, estados financieros y noticias/catalizadores | F5 parcial, SEC pendiente |
| U7 Inteligencia artificial | Solicitud explícita bajo demanda, dictámenes técnico, cuant, macro, fundamental y riesgo, abogado del diablo, síntesis del Director; fuentes, desacuerdos, incertidumbre, condiciones de invalidación, bitácora y acceso a datos/método; nunca inventar estadísticas | F11–12 pendientes |

El gráfico debe soportar inicialmente velas, volumen, crosshair, OHLC, zoom, desplazamiento, escalas, 15Min/1H/4H/1D/1W según datos, temas claro/oscuro, overlays de Kalman, niveles, estados de régimen, eventos, bandas y paneles sincronizados de volatilidad/indicadores; capas apagables. Herramientas de dibujo: líneas, horizontales, Fibonacci, guardado local; RSI, MACD, ATR, Bollinger y medias móviles se calculan localmente con fórmulas explícitas y tests; comparación de activos, varios paneles y replay como evolución. No confundir compresión (descriptor) con familia de patrón. Escenarios visualmente separados del histórico; no proyectar si no apto. Navegación de ocho páginas aprobada conceptualmente; iconos, paleta y disposición exacta pendientes de revisión visual. UAT con datos ficticios claramente rotulados y luego datos autorizados reales.

Criterios UX: mismo activo y contexto en las 8 páginas, cambio de símbolo sin datos cruzados, estados carga/vacío/error/desactualizado, teclado y accesibilidad, rendimiento razonable con históricos paginados, leyendas y ayudas comprensibles, click en patrón lleva a evidencia; las estadísticas avanzadas se organizan en pestañas dentro de cada página, no se saturan todas en resumen. No usar valores simulados para suplir fallos de datos reales. Precálculo/caché al cierre disponible; modelos pesados programados; escenarios costosos e IA bajo demanda. Objetivos de rendimiento medibles por benchmark antes de fijar SLA.

## 7. Inteligencia del mercado y agentes

Scanner general por universo, patrón, estado, convergencia, cobertura, régimen, volatilidad, sector, fuerza relativa y fecha de actualización. Explorar filtros y orden sin identificar score como ranking de rentabilidad. Click conduce a U0 del ticker. Alertas por eventos y calidad, deduplicadas por activo/episodio/timestamp y con historial; se activan solo con fuente válida. Panel macro y de sectores, watchlists; investigación programada local cuando PC disponible. No depende de TradingView.

Propuesta de organización: OWNER decide alcance/gasto; Director científico estratégico coordina contratos y criterios, no cada tarea. Equipos independientes de ingeniería de datos, estadística/backtesting, econometría/regímenes, ML, backend/integración y UX/gráficos. Auditor científico y de riesgos revisan sin autoaprobar trabajo propio; abogado del diablo cuestiona hipótesis. Agentes de runtime distintos de agentes de desarrollo: analista técnico, cuantitativo, macro, fundamental, flujos, derivados cuando aplique, noticias, riesgos, auditor y síntesis. IA bajo demanda y opcional; si no disponible, el sistema científico sigue operativo. No pasar claves ni datos innecesarios a modelos externos; registrar fuente y versión. Knowledge Layer puede usar Markdown/Obsidian local; bitácora enlaza evidencia a hipótesis, no guardar datos licenciados en repositorio público.

## 8. Hoja de ruta incremental y dependencias

**Backlog de ejecución:** [BACKLOG_V2.md](BACKLOG_V2.md) indexa los 20 issues #8–#27, sus responsables propuestos, dependencias parciales, olas I0–I4 y condiciones de autorización. Los 13 hallazgos permanecen abiertos hasta evidencia de cierre.

No sustituir F1–13 ni crear fases ficticiamente cerradas. Epics propuestos:
| Epic | Alcance y salida comprobable | Dependencia |
|---|---|---|
| A | Auditoría baseline; PR #4/#5 preservados; matriz de componentes y pruebas, dependencias reproducibles | Inicio |
| B | Calidad y comparación IEX/SIP, acceso gratuito comprobado o alternativa explícita, RAW/NORMALIZED y calendario, manifiestos | A |
| C | Validación real F7.1/F4.1-R, F6.1/F7, modelos y universo diversificado; resultados auditables, correcciones de fuga | A/B |
| D | F8-A estudio de eventos, casos similares, inferencia; F8-B backtesting con costos; controles de leakage y holdout | C |
| E | Distribuciones y regímenes, intermercado, macro, gestión de riesgo; validación de calibración | D (investigación exploratoria paralela permitida) |
| F | Visor y API: U0/U1/U2 primero con datos ficticios, luego integración real C; U3–U7 según contrato y evidencia | En paralelo A–D, sin presentar modelos no validados |
| G | F9 ML, F10 ensemble, ablation y calibración OOS; F11 knowledge y registro de experimentos | D/E; F11 puede empezar antes |
| H | F12 agentes y F13 scanner/alertas, fundamentales, Centinela, integración, opciones diferidas | C–G según módulo; no exigir ML para scanner descriptivo |
| I | Auditoría independiente, pruebas prospectivas en simulación y UAT de las ocho páginas; matriz de aceptación, seguridad y costos | A–H |

Ruta crítica científica A -> B -> C -> D -> E/G -> I; UX puede avanzar en paralelo usando contratos y fixtures. Integración por PRs pequeños con CI, revisión independiente y un candidato único; no merges automáticos ni cambios a visibilidad. Cada epic se descompone en issues con alcance, dependencias, tests, evidencia, decisión de aceptación. Registrar cambios con ADR/acta y versionar resultados reproducibles agregados (no datos restringidos). Congelar criterios antes de experimentos. Etiquetas de estado: propuesto, implementado, validado sintético, validado real, validado OOS, aprobado; ninguno equivale a garantía futura.

## 9. Puertas de aceptación y asuntos abiertos

- G0 documental: OWNER revisa alcance y propuestas; respetar decisión de mantener público y revisar qué información sensible no debe publicarse. No cambiar visibilidad de forma unilateral.
- G1 datos: verificar permisos y cuotas Basic, feed y ajustes, calendario y disponibilidad; dataset versionado; sin claves en logs/commits.
- G2 ciencia descriptiva: reproducir causalidad real y pruebas #4/#5, validar outputs con flags, documentar modelos permitidos por finalidad.
- G3 investigación predictiva: protocol preregistrado, ausencia de leakage (incluidas etiquetas futuras y resultados de episodios), baselines y OOS, intervalos, costos, registro de variantes; no certificar ventaja si no supera criterios acordados.
- G4 interfaz: ocho páginas con sincronización, gráfico y herramientas, accesibilidad, fecha/fuente/estado visible; no confundir simulación con dato real.
- G5 integración: tests offline/sintéticos/reales autorizados, evaluación prospectiva, revisión independiente, seguridad y presupuesto verificados; no órdenes reales.
- Decisiones abiertas: límites exactos de universo e históricos, benchmarks y umbrales de aceptación estadística, tecnología y licencia de visualización, almacenamiento y retención, proveedor IA y cuota (sin gasto nuevo), alcance de opciones, controles de privacidad (visibilidad pública decidida), diseño visual definitivo. No bloquear documentación por estas propuestas; resolver antes de los trabajos dependientes.

## 10. Referencias metodológicas para verificar antes de implementar

- Lo, Mamaysky y Wang (2000), Foundations of Technical Analysis, https://www.nber.org/papers/w7613 : distribuciones condicionadas a patrones.
- Corsi (2009), HAR-RV, https://doi.org/10.1093/jjfinec/nbp001 : volatilidad realizada.
- Gu, Kelly y Xiu (2020), Empirical Asset Pricing via Machine Learning, https://doi.org/10.1093/rfs/hhaa009 : ML financiero; no garantiza éxito de Quant.
- Bailey et al., Probability of Backtest Overfitting, https://ssrn.com/abstract=2326253 ; Bailey y López de Prado, Deflated Sharpe Ratio, https://ssrn.com/abstract=2460551 .
- Harvey, Liu y Zhu (2016), https://doi.org/10.1093/rfs/hhv059 : múltiples pruebas.
- Politis y Romano (1994), Stationary Bootstrap, https://doi.org/10.1080/01621459.1994.10476870 .
- Gneiting y Raftery (2007), Proper Scoring Rules, https://doi.org/10.1198/016214506000001437 .
- Alpaca: https://docs.alpaca.markets/docs/market-data-faq ; FRED/ALFRED: https://fred.stlouisfed.org/docs/api/fred/ ; SEC: https://www.sec.gov/edgar/sec-api-documentation ; Cboe: https://www.cboe.com/tradable_products/vix/vix_historical_data ; gráficos: https://github.com/tradingview/lightweight-charts .
- Referencias internas: [arquitectura](ARCHITECTURE.md), [roadmap](ROADMAP.md), [validación](VALIDATION.md), [decisiones de modelos](MODEL_DECISIONS.md), [fuentes](DATA_SOURCES.md), [Fase 7](phases/PHASE_7_PATTERN_ENGINE.md). Las referencias externas son bibliografía de trabajo; no certifican disponibilidad ni licencia específica de la cuenta.

## 11. Límites y registro

Este documento captura las decisiones de producto y las propuestas científicas discutidas al 24/12/2026. No modifica código ni declara que los nuevos módulos estén implementados. El PR documental y issue #6 registran el plan en GitHub; no alteran el estado de main ni autorizan iniciar ejecución. La revisión del plan y la descomposición en issues son el siguiente paso de gobernanza.
