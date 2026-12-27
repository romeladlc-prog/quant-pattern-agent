# Validación de pronósticos y particiones temporales (#14 y #16)

**Estado:** los pronósticos y los regímenes tienen una primera ejecución real con precios ajustados por split. Las particiones de #16 solo están probadas con series sintéticas. GARCH y EGARCH dejan de figurar como validados para pronosticar volatilidad. No cierra AC-04 ni AC-06. Los umbrales son candidatos: falta ratificarlos y una revisión independiente.

## 1. Pronósticos (#14)

### Objetivos

| Objetivo | Definición | Uso |
|---|---|---|
| `variance`, h = 1, 5, 10, 20 | V(t,h) = suma de r² de las h barras posteriores a t | Principal |
| `return`, mismos h | Suma de retornos logarítmicos posteriores a t | Principal |
| `rv20_next` | RV20(t+1), con 19 de sus 20 retornos ya conocidos en t | Solo para comparar con la Fase 4.1 |

### Modelos

- **Varianza:** media histórica, persistencia (20 barras), EWMA (λ = 0.94), HAR directo sobre 1/5/22 barras, GARCH, EGARCH y GJR-GARCH de Fase 4.
- **Retorno:** cero, media histórica, AutoReg y Kalman (nivel y tendencia).
- Todos se reajustan en cada fecha con datos hasta esa fecha. Un ajuste fallido queda como `fit_failed` y no se sustituye. También se marcan los no estacionarios, los no convergentes y los HAR fuera de rango.
- El HAR usa retornos diarios al cuadrado, una medida ruidosa. Acepta varianza realizada intradía cuando haya datos aptos.
- ARIMA no está incluido.

### Comparación

- **Pérdida principal:** QLIKE en varianza y error cuadrático en retorno. RMSE y MAE de volatilidad se informan, pero no deciden: con h corto premian pronósticos por debajo de la volatilidad real.
- **Por fecha:** se promedia entre activos en cada fecha y se prueba la serie de fechas. Las barras de activos distintos en un mismo día no cuentan como observaciones independientes.
- **Inferencia:** varianza de largo plazo por cosenos (Lazarus et al., 2018), intervalo del 95 % y corrección de Holm sobre todos los modelos y horizontes de cada comparación.
- **Muestra:** con menos de 30 fechas independientes el resultado es `insufficient_sample`. Con 756 barras y paso 5, h = 20 siempre queda ahí: solo hay 25.

La primera versión usaba Newey-West y bootstrap por bloques. En una simulación con modelos iguales y 100 fechas rechazaba el 12 % de las veces en h = 20, en lugar del 5 %. La versión actual rechaza entre el 4.5 % y el 5.6 % en los nueve casos simulados, todos con diferencias simétricas. Con diferencias muy asimétricas (lognormales), algo posible con QLIKE, rechaza entre el 7 % y el 8 %: un p cercano a 0.05 pide cautela.

### Por qué el ranking de la Fase 4.1 no sirve para elegir modelo

RV20(t+1) es casi toda conocida en t. En la ejecución sintética (5 series, 101 fechas):

| Pronóstico de RV20(t+1) | RMSE | MAE |
|---|---|---|
| GARCH | 0.00382 | 0.00252 |
| Persistencia | 0.00383 | 0.00244 |
| Predecir cero para el único retorno desconocido | 0.00459 | 0.00252 |

Un pronóstico vacío iguala el MAE de GARCH. Además, en 4.1 las familias ARCH recibieron los 19 retornos conocidos y HAR-RV no, así que la diferencia 0.00490 frente a 0.00806 no compara modelos en igualdad de condiciones. Son números sintéticos; falta repetirlo con datos reales.

### Precios sin ajustar

`StockBarsRequest` no fija `adjustment` y Alpaca devuelve `raw` por defecto. La muestra de 4.1 incluye los splits 10:1 de NVDA y AVGO de 2024, que aparecen como caídas falsas cercanas al 90 %. Confirmado el 27/12/2026 con el feed `iex` ([#13](https://github.com/romeladlc-prog/quant-pattern-agent/issues/13)). `validate_forecasts.py` se detiene ante un retorno diario mayor que 0.64 en logaritmo. No detecta splits 3:2: no sustituye a #12.

`export_adjusted_bars.py` descarga con el contrato del PR #29, ajusta por splits y escribe los CSV para `--csv-dir`. Falla si queda un salto sospechoso.

### Primera ejecución real, fijada antes de ver resultados

- Barras 1Day ajustadas por split desde 2023-09-14, feeds `iex` y `sip`, configuración por defecto.
- `--evaluation-end 2026-09-18`, el final de la muestra de 4.1. Las etiquetas posteriores quedan sin abrir para una prueba futura.
- Se informa el resultado sea cual sea. No se cambian parámetros después de verlo.

### Resultado de la primera ejecución real (27/12/2026)

ARM, NVDA, AMD, AVGO y QQQ, 1Day, 101 fechas de decisión, etiquetas hasta el 2026-09-16. Una sola ejecución por feed. Protocolos `9a1f0dd64605` (IEX) y `b94a549a7f1b` (SIP). Las conclusiones coinciden en ambos feeds.

| Pregunta | Respuesta |
|---|---|
| ¿Algún modelo de volatilidad supera a la persistencia? | No de forma concluyente. GARCH, GJR-GARCH y EWMA tienen menor QLIKE medio en todos los horizontes, pero el menor p de Holm es 0.29. |
| ¿GARCH supera a EWMA? | No de forma concluyente (menor p de Holm entre todos los modelos: 0.18). |
| ¿Algún modelo de retorno supera a predecir cero? | No. El p de Holm es 1 en todos. |
| ¿Horizonte de 20 barras? | Muestra insuficiente: 23 a 25 fechas independientes. |
| ¿Se repite el problema de RV20(t+1)? | Sí. Predecir cero para lo desconocido da MAE 0.00415; GARCH, 0.00454 (IEX). |

"Sin diferencia clara" no demuestra que los modelos sean iguales: con 101 fechas y 24 comparaciones por familia, la prueba solo detecta diferencias grandes.

**EGARCH no es utilizable así.** Falla o da un valor no finito en 24 filas por feed y a veces da varianzas absurdas, incluso a una barra. Los casos extremos son pocos y se concentran en NVDA y AVGO, entre el 2024-09-16 y el 2024-10-21. Aparecen con errores normales y con t de Student, y muchos tienen estado `ok`: el filtro de estado no basta. La causa no está determinada.

A más de una barra hay además un defecto del evaluador: con errores t la varianza esperada de EGARCH no es finita (Nelson, 1991), y promediar simulaciones no la estima. No se corrige sobre este resultado: queda para el protocolo AC-06/2. Afecta poco al resto, porque solo quita 6 celdas comunes por horizonte y añade 4 comparaciones a la familia de Holm.

**Estado de los modelos.** `volatility_forecast` queda sin ningún modelo validado. GARCH y EGARCH siguen como candidatos. El Pattern Engine usa GARCH solo para describir la volatilidad actual (`volatility_description`); sus resultados no cambian.

### Cambios tras la auditoría independiente ([#8](https://github.com/romeladlc-prog/quant-pattern-agent/issues/8#issuecomment-8108079865))

No se repitió la ejecución real: ninguno cambia su conclusión.

- `--evaluation-end` incluye ahora la fecha indicada. En la ejecución real, con `2026-09-18`, la barra de ese día quedó fuera.
- Los ajustes usan un solo hilo BLAS y queda en `protocol.json`. Antes, los ARCH variaban hasta 4e-4 en términos relativos según los hilos, así que repetir aquella ejecución no dará cifras idénticas.
- `validate_forecasts.py` ya no descarga: exige `--synthetic` o `--csv-dir`. La descarga devolvía precios sin ajustar y se detenía en los splits.

### Ejecución

```powershell
python validate_forecasts.py --synthetic --jobs 4
python validate_forecasts.py --csv-dir <carpeta> --evaluation-end 2026-06-30
```

`protocol.json` se escribe antes de calcular, con configuración, modelos, pérdidas, versiones y hash de los datos. `--evaluation-end` deja sin abrir las etiquetas posteriores. Lo ya visto en 4.1 es muestra de desarrollo: una prueba final limpia exige datos nuevos.

## 2. Snapshots, etiquetas y particiones (#16)

| Módulo | Contenido |
|---|---|
| `decision_snapshots.py` | Una fila al detectar y otra al confirmar, copiadas del `PatternResult` de esa barra. Sin `score_max`, estado final ni evidencia final. |
| | Etiquetas en tabla aparte. Van desde la apertura de la primera barra que empieza después de `decision_at` hasta el cierre de la última. `mature` solo si su última barra estuvo disponible antes de `as_of`; si no, `immature` y sin valor parcial. |
| | Manifiesto de folds en JSON y un verificador que recalcula la purga desde los índices guardados. |
| `data_freeze.py` | Copia inmutable de las barras con SHA-256 e identificador derivado del contenido. Exige fuente, feed, ajuste y timeframe, y rechaza un índice con información, que se perdería. |
| `window_preprocessor.py` | Escalado e imputación robustos ajustados solo con train. |
| `point_in_time_splits.py` | Copia sin cambios del PR #28 (`b6f79a30`). |

`decision_at` es la disponibilidad de la barra y la aporta quien llama. Si falta, el código falla. Los datos congelados son datos con licencia: no se suben a Git.

**Límites.** La etiqueta parte de una apertura posterior a la decisión, que no es un precio de ejecución garantizado, y deja fuera el movimiento entre la decisión y esa apertura. Detección y confirmación de un mismo episodio pueden caer en folds distintos: la purga evita la fuga de etiquetas, no la dependencia entre ellas. Falta conectar el contrato temporal de #11 y probar con varios activos reales.

## 3. Reutilización

Origen: [TalyxTerminal](https://github.com/TalyxTerminal/TalyxTerminal) en `d24906dfe47a4798a931ce7824e06b8b2844c7d5`, Apache-2.0. Copias de la licencia y del aviso en `third_party/TalyxTerminal/`.

| Componente | Decisión | Motivo y cambios |
|---|---|---|
| `generators.py`: `WindowPreprocessor` | Adaptado | Falla si una variable no tiene datos en train; el original la convierte en cero. |
| `generators.py`: `assert_no_split_leakage` | Adaptado | Comparación estricta: el original admite una etiqueta disponible en el mismo instante de la decisión. |
| `generators.py`: `build_rolling_splits` | No copiado | El PR #28 ya lo cubre. El original toma el máximo entre activos e ignora los marcados con −1 si otro tiene fecha. |
| `generators.py`: `check_signal_lookahead` | No copiado | `prefix_check` de Quant ya compara prefijos con igualdad exacta. |
| `freeze_store.py` | Adaptado en parte | De 1080 líneas se conservan el hash por contenido, el manifiesto, la escritura atómica y la verificación. Sin SQLite, bloqueos, enlaces ni SDK de Talyx, y sin dependencias nuevas. |

**Tests.** `tests/test_talyx_validation_adapted.py` adapta cuatro casos de tres archivos de Talyx: partición con purga, preprocesado frente a valores extremos en test, purga que no deja folds y material corrupto. Se omiten las secciones que dependen de su SDK, SQLite o LightGBM.

## 4. Pendiente

1. Protocolo AC-06/2: quitar EGARCH o fijar antes una regla que rechace pronósticos absurdos, y ampliar activos e historia para ganar potencia. SIP llega hasta 2016. Fijarlo antes de ejecutar.
2. Ratificar umbrales, λ, paso, horizontes y familia de Holm.
3. Revisión científica independiente. El autor no aprueba este trabajo.
