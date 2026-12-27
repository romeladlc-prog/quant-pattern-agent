# Decisiones de modelos y estructura

Decisiones tomadas con el audit de Fase 4.1 sobre 756 fechas comunes de ARM, NVDA, AMD, AVGO y QQQ, usando ocho fechas de prueba por activo. Son decisiones de arquitectura, sujetas a nueva evidencia.

| Componente | Decisión | Evidencia o límite |
|---|---|---|
| AutoReg y ARIMA | `benchmark_only=true`; mantener código. | Cada uno mejoró el RMSE de retorno cero en 2/5 activos; no hubo ventaja estable. ARIMA usó grid reducido p,q=0..2 en walk-forward. |
| GARCH | Candidato, **no validado para pronosticar** (#14, 27/12/2026). El Pattern Engine lo usa solo para describir la volatilidad actual. | Sin ventaja concluyente sobre EWMA en 34 activos desde 2016 ([AC-06/2](PROTOCOLO_AC06_2.md)). El RMSE 0.00490 de 4.1 medía volatilidad casi toda ya conocida y no permite elegir modelo. |
| EGARCH | Candidato, **no validado para pronosticar** (#14). | Pronósticos absurdos o fallidos en NVDA y AVGO en 2024. El RMSE 0.00506 de 4.1 tiene el mismo problema. |
| GJR-GARCH | Posible redundancia; no eliminar aún. | Resultados próximos a GARCH en muchos folds, con un fallo de ajuste en AVGO. |
| HAR-RV | Benchmark de volatilidad. | RMSE promedio 0.00806 en 4.1, no comparable: las familias ARCH recibieron 19 retornos conocidos y HAR-RV no. |
| Kalman local level | Especificación recomendada para nivel. | 3% de ajustes en borde; RMSE de innovación 10.76, menor que local linear trend. No produce slope. |
| Kalman local linear trend | Solo para describir slope, con advertencia. | 57% de ajustes en borde; RMSE de innovación 11.47. |
| HMM2 y Markov2 | Conservar solo como descripciones de regímenes. Desde el 27/12/2026 **no** son `stable_for_current_use` (auditoría #8; reversible). | Revalidados con datos reales (27/12/2026): reproducibles, pero el significado del régimen cambia a veces al reajustar. Antes: `legacy_pre_revalidation`: "convergieron en los cinco activos" con el flag permisivo de hmmlearn y Markov sin RNG reproducible; un solo corte por activo, no una prueba de estabilidad futura. Etiquetas arbitrarias. Ver [PHASE_4_1_REVALIDATION.md](phases/PHASE_4_1_REVALIDATION.md). |
| HMM3 y Markov3 | No considerar estables (siguen experimentales). | `legacy_pre_revalidation`: HMM3 tuvo acuerdo entre inicializaciones irregular; Markov3 convergió en 2/5 activos. |
| Hurst, Shannon y permutation entropy | Features descriptivas. | No son motores de decisión ni señales. |
| PELT change points | Descripción retrospectiva. | Fracción robusta ante parámetros: RV20 0.790, slope Kalman 0.814, retornos 0.466. |

Estas decisiones están codificadas en `src/models/model_status.py` (Fase 6.1). Cada ajuste devuelve `model_status`; HMM3 y Markov3 se pueden ejecutar, pero llevan `experimental=true`, `warning="unstable_across_assets"` y emiten `UserWarning`. Una capa futura debe usar `validated_models(purpose)` (solo componentes estables, no experimentales ni benchmark) o `allowed_models(purpose)` si acepta advertencias documentadas:

| Modelo | Metadata |
|---|---|
| AutoReg, ARIMA | `benchmark_only=true`, `role=benchmark_return` |
| GARCH | `role=candidate_volatility`, permitido para `volatility_description` con `warning=no_clear_gain_over_persistence_or_ewma`; no aparece en `validated_models` |
| EGARCH | `role=candidate_volatility`, `warning=unstable_forecasts_nvda_avgo_2024`, sin validación de uso |
| GJR-GARCH | `role=possibly_redundant_volatility`, sin validación de uso |
| HAR-RV | `role=benchmark_volatility`, `benchmark_only=true` |
| Kalman local level | `role=stable_level_state`, validado para `level` |
| Kalman local linear trend | `role=slope_description`, permitido para `slope_description` con `warning=boundary_estimates_57pct_less_stable`; no aparece en `validated_models` |
| HMM2, Markov2 | permitidos para `regime_description`, no estables, `warning=regime_meaning_can_change_between_refits` |
| HMM3, Markov3 | `experimental=true`, `warning=unstable_across_assets` |
| PELT | Descripción retrospectiva; útil en RV20 y slope Kalman, no en retornos |
| Hurst, entropías | `descriptive_feature` |

La implementación de Kalman de Fase 4 no cambió: `fit_local_linear_trend` sigue disponible y su salida declara su estado.

## Decisiones de Market Structure (Fases 6 y 6.1)

| Componente | Decisión | Evidencia o límite |
|---|---|---|
| Niveles históricos | **As-of obligatorio**. Todo uso histórico (validación, Pattern Engine, backtesting) debe usar `levels_history`, `build_levels_asof` o `detect_breakouts(bars)`; nunca `cluster_levels` de muestra completa para eventos pasados. | El clustering final fusiona, desplaza u omite niveles con swings posteriores; los tests de prefijo demuestran la invariancia de la versión as-of. |
| Breakouts | Cruce de la barra *i* contra niveles as-of de *i−1*. `breakout_state` activo solo durante `breakout_max_age_bars` (5 por defecto). | Antes el snapshot devolvía el último breakout histórico sin límite. |
| Latencia de pivots | Un swing fractal existe desde `confirmed_at` (2 barras tras el extremo, con 3/2 barras); el ATR reversal tiene latencia variable registrada. Las capas futuras deben fechar por `confirmed_at`, no por `timestamp`. | El timestamp del extremo es anterior a su disponibilidad. |
| Gaps | Ruidosos con IEX; **no** pueden ser condición principal del Pattern Engine y su peso futuro debe ser bajo. Requieren calibración con feed consolidado antes de confiar en ellos. No se optimizan todavía. | 548–690 de 756 días diarios marcados como gap por activo en Fase 6 (IEX, umbral 0.2%). |
| Feed | `ALPACA_DATA_FEED` único para módulos y validadores; SIP por defecto para históricos desde el 2026-12-26 (decisión de Romel, evidencia en `DATA_SOURCES.md`); antes, IEX. Si SIP falla, no se sustituye por IEX. Feeds distintos solo en comparaciones explícitas (`feed=`). | Fase 6 forzaba IEX mientras Data Layer usaba el feed por defecto de la suscripción. IEX afecta a volumen, gaps, ATR y pivots. |
| Semanas | Usar solo barras 1Week con `is_complete=True` en análisis histórico. | La última semana puede estar abierta cuando `end` cae antes del viernes 16:00 ET. |
| Fuerza relativa | Unión por timestamp exacto sin relleno; filas con `benchmark_available=false` dan NaN. | Evita forward-fill implícito de pandas 2.x. |

## Decisiones del Pattern Engine (Fase 7)

| Componente | Decisión | Motivo o límite |
|---|---|---|
| Score | `convergence_score` en [0,1]: media ponderada de componentes, cada uno `S/(E+A)`. Pesos heurísticos en `src/patterns/config.py`, **no optimizados**. | Mide convergencia de evidencia, no probabilidad, retorno ni señal. Optimizarlo exigiría la Fase 8 con validación fuera de muestra. |
| Evidencia ausente | `None`, excluida del componente; un componente sin evidencia evaluable se excluye del score. | La ausencia de contexto no se convierte en cero ni en penalización. |
| Evidencia en contra | Siempre se calcula y se reporta en `evidence_against`; reduce el componente. | No se oculta evidencia contradictoria. |
| Modelos de régimen | Solo HMM2 y Markov2 (`allowed_models("regime_description")`); 3 estados nunca se consultan. | Decisión de Fase 4.1. |
| Re-ajuste | Walk-forward por posición de barra (`min_train` 252 en 1Day, 150 en 4Hour; cada 63/42 barras); salidas filtradas, no suavizadas. | Prefijo invariante; coste razonable. |
| Markov2 | `fit_markov_regimes` pasa `rng` a statsmodels ≥ 0.15. | Sin ello el ajuste cambiaba entre ejecuciones (hallado por los tests de prefijo). |
| GARCH en patrones | Recursión GARCH(1,1) explícita con backcast del entrenamiento. | El filtro fijo de `arch` usa límites de varianza de toda la muestra (fuga de ~2e-7). |
| Change points | PELT en ventana móvil de 120 barras, `min_size` 10, "reciente" ≤ 15 barras. | PELT completo es retrospectivo; la ventana móvil añade latencia explícita. |
| Hurst y entropía | Solo evidencia opcional (peso 0.5) y nunca requerida. | Features descriptivas (Fase 4.1). |
| Gaps | Evidencia auxiliar, peso 0.25, nunca requerida, solo si ≥ 0.5 ATR y ≥ 0.5%; se registran descartes. | Decisión de Fase 6 (ruido IEX). |
| Mean reversion | Requiere z extremo **y** evidencia de agotamiento; con estructura y régimen persistentes el score se limita a 0.40 y no confirma. | Evitar activación fuerte contra tendencias persistentes. |
| Divergencias | Una divergencia sola no confirma; hace falta ruptura de neckline. | Requisito de evidencia no divergente. |
| Multi-timeframe | Solo el estado del timeframe superior entra al score (una evidencia de estructura); los demás son contexto descriptivo. | Sin score multi-timeframe optimizado todavía. |
| Episodios abiertos | `is_open=True` en `pattern_events.csv`; su estado final es provisional. | La Fase 8 no debe tratarlos como cerrados. |
| Estado macro (`macro_status`) | Por barra, solo con filas `available_at <= cierre`: `missing` (familia no suministrada), `not_yet_available` (sin historia as-of-safe utilizable aún), `excluded_not_asof_safe` (había filas conocidas, ninguna as-of-safe), `asof_safe`. | Fase 7.1: el estado decidido con toda la muestra cambiaba resultados pasados. El CSV de FRED sin clave (revisión actual) nunca entra en el histórico. |
| Contexto multi-timeframe y HMM2 | Toda clave de timeframe pedido existe aunque no tenga datos; HMM2 se ajusta con un hilo OpenMP. | Fase 7.1: invariancia por prefijo exacta. |

### Revalidación pendiente de Fase 4/4.1 (tras Fase 7)

Las conclusiones de GARCH y Markov2 de la tabla de Fase 4.1 se consideran **provisionales hasta repetir la validación con datos reales**. No hay resultados nuevos; solo se identifica qué puede cambiar:

- **Markov2/Markov3** (`fit_markov_regimes`, usado por `validate_models.py` y `validate_walk_forward.py`): con statsmodels ≥ 0.15 ahora se pasa `rng=random_state`. Las corridas de Fase 4/4.1 con statsmodels ≥ 0.15 no eran reproducibles, así que convergencia, parámetros, estados y la fila de regímenes de `summarize_phase4_1.py` pueden cambiar. Con statsmodels < 0.15 el código no cambia.
- **GARCH/EGARCH/GJR-GARCH en Fase 4/4.1** (`arch_one_step`): **no se modificó**. Sigue usando el filtro fijo de `arch`, cuyos límites de varianza usan toda la muestra suministrada (fuga estimada ~2e-7 en el Pattern Engine). La corrección causal de Fase 7 solo aplica a `src/patterns/quant_context.py`. Los RMSE 0.00490/0.00506 no deberían cambiar al repetir, pero conservan esa fuga mínima; corregirla en Fase 4 sería un cambio metodológico aparte, no hecho.
  - **Corrección (#14, arch 9.0.0):** esa fuga no aparece en `arch_one_step`. Perturbar o quitar barras futuras, incluso con un salto de split 10:1, no cambia ningún valor pasado (`tests/test_forecast_evaluation.py`). La fuga pequeña está en `conditional_volatility` del resultado fijo, cuyo valor inicial usa la media de toda la muestra; `arch_one_step` usa `forecast`, que la recalcula con los parámetros. Los RMSE de 4.1 tienen otro problema: ver [VALIDACION_PRONOSTICOS_V2.md](VALIDACION_PRONOSTICOS_V2.md).
- **HMM2/HMM3** (Fase 7.1, PR #4): el ajuste usa un hilo OpenMP (antes KMeans de hmmlearn no era reproducible bit a bit) y `fit_quality` distingue la convergencia real del flag permisivo de hmmlearn (`monitor_.converged` es True aunque el EM baje o agote iteraciones). Los `converged` de 4.1 usaban ese flag.
- Sin cambios: AutoReg, ARIMA, HAR-RV, Kalman y PELT (solo añaden `model_status`).

Los resultados de regímenes de 4.1 (HMM2/HMM3/Markov2/Markov3) quedan como **`legacy_pre_revalidation`**. La revalidación específica es `validate_regime_reproducibility.py`: 8 folds walk-forward más el corte original, convergencia estricta, reproducibilidad, sensibilidad a semilla y acuerdo entre folds. Ver [PHASE_4_1_REVALIDATION.md](phases/PHASE_4_1_REVALIDATION.md). Convergencia, reproducibilidad y estabilidad son conceptos distintos, y `converged=True` no significa que el modelo sea útil para predecir.

Revalidar regímenes con `validate_regime_reproducibility.py`, y los forecasts con `validate_models.py`, `validate_walk_forward.py` y `summarize_phase4_1.py` (ver [PHASE4_1_SETUP.md](../PHASE4_1_SETUP.md)) y comparar con la Fase 4.1 original.

El `stability_score` de Fase 4.1 es técnico y usa criterios distintos para forecasts y diagnósticos. No se debe leer como probabilidad de acierto. El archivo local `phase4_1_results/stability_scores.csv` se regenera con `summarize_phase4_1.py`; no se versiona porque es un resultado de ejecución.
