# Protocolo AC-06/2: pronósticos con más activos e historia (#14)

**Fijado y publicado antes de calcular ningún pronóstico.** La primera versión se publicó antes de descargar los datos; la segunda, después. Código: `validate_forecasts_extended.py`. Las reglas son candidatas: falta que Romel las ratifique. Si algo cambia después de ver resultados, será otro protocolo (AC-06/3) y se dirá.

**Versión 2 (27/12/2026).** La auditoría pidió tres cambios (P1, P2 y P3, [#8](https://github.com/romeladlc-prog/quant-pattern-agent/issues/8#issuecomment-8108922824)) antes de calcular ningún pronóstico. Sustituye a la versión de `b632b2e`.

**Datos.** La primera descarga excluyó XLE, TSLA y WMT por un fallo técnico: Alpaca corta la consulta conjunta de acciones corporativas en 1000 registros sin avisar y faltaban sus splits. El exportador consulta ahora activo por activo y la descarga se repite completa. No se calculó ningún pronóstico con la primera.

## Pregunta

¿Algún modelo pronostica la volatilidad mejor que una media exponencial simple (EWMA), o el retorno mejor que predecir cero, en fechas donde este proyecto aún no ha puntuado pronósticos?

## Datos

| Regla | Valor |
|---|---|
| Fuente | Alpaca SIP, 1Day, ajustado por splits con el contrato del PR #29 |
| Periodo descargado | 2016-01-04 a 2026-09-18, ambos incluidos |
| Etiquetas selladas | Las posteriores al 2026-09-18 no se descargan. Una barra posterior detiene la ejecución. |
| Universo | 34 activos fijos: 8 ETF (SPY, QQQ, IWM, DIA, XLE, XLV, TLT, GLD) y 26 acciones de varios sectores |
| Acciones | NVDA, AMD, AVGO, AAPL, MSFT, AMZN, META, GOOGL, TSLA, CSCO, INTC, TXN, QCOM, ORCL, ADBE, JPM, BAC, V, XOM, CVX, UNH, PG, KO, WMT, COST, HD |
| Exclusión | Solo por datos: ajuste no soportado, salto diario mayor que 0.64 en logaritmo, o menos del 99 % de las sesiones de SPY. Se registra el motivo. |
| Fechas comunes | Deben cubrir al menos el 99 % de las sesiones de SPY. Si no, se excluye el activo con más sesiones ausentes (en empate, el último de la lista) y se repite. |
| Mínimo | 20 activos utilizables; con menos, no se ejecuta |

ARM no entra: cotiza desde 2023. El universo son empresas grandes hoy, así que tiene **sesgo de supervivencia**: los resultados no valen para empresas que cayeron o desaparecieron. Los retornos son de precio, sin dividendos, lo que afecta sobre todo a TLT y a la media histórica. Con hasta un 1 % de sesiones ausentes, algún retorno puede abarcar dos sesiones.

## Periodos

- **Principal ("unseen"):** etiquetas que terminan antes del 2023-09-14. Aquí decide el estudio.
- **Reciente ("recent"):** decisiones desde el 2023-09-14. Ya se puntuó con 5 de los activos en 4.1 y AC-06/1, así que solo sirve para comprobar que el signo se mantiene.
- Una etiqueta que cruza la frontera no entra en ninguno.
- **Sensibilidad:** el periodo principal se informa también sin febrero a junio de 2020. No decide nada.

Los precios desde 2022 de parte de los activos ya se usaron para validar patrones. No se puntuaron pronósticos con ellos.

## Modelos y comparaciones

Ventana expansiva, primer entrenamiento de 504 retornos, una decisión cada 5 sesiones, horizontes de 1, 5, 10 y 20. Se reajusta en cada decisión. λ de EWMA 0.94.

| Familia | Referencia | Modelos | Pérdida | Pruebas |
|---|---|---|---|---|
| `variance_vs_ewma` (principal) | EWMA | HAR, GARCH, GJR-GARCH; EGARCH solo a 1 sesión | QLIKE | 13 |
| `return_vs_zero` (principal) | Retorno cero | Media histórica, AutoReg, Kalman nivel y tendencia | Error cuadrático | 16 |
| `ewma_vs_persistence` | Persistencia de 20 sesiones | EWMA | QLIKE | 4 |

- Se promedia entre activos por fecha y se prueba la serie de fechas (varianza por cosenos), con Holm dentro de cada familia y periodo.
- **Nivel del 1 %**, no del 5 %: con pérdidas muy asimétricas la prueba nominal del 5 % rechaza entre el 7 % y el 8 %. Un p de Holm entre 0.01 y 0.05 se informa como indicio, no como resultado.
- **Asimetría.** Se publica la de cada serie de diferencias. Si supera 3 en valor absoluto, un resultado significativo se lee como `skewed_indication` y no puede ser candidato.
- **Error real.** En las simulaciones de la auditoría, la probabilidad de que una familia de 13 dé un falso resultado a favor del modelo llega a cerca del 3 %, no al 1 %. Además hay dos familias principales y Holm corrige dentro de cada una, así que el error conjunto es mayor.
- El error cuadrático del retorno pesa más los activos volátiles.
- Con menos de 30 fechas independientes el resultado es `insufficient_sample`.

## Pronósticos inutilizables

La regla es igual para todos los modelos. Un pronóstico de varianza no se usa si no es finito, es menor que el 1 % de la media o supera 10 veces el máximo de la varianza a h sesiones vista en el entrenamiento. Se sustituye por la media histórica y se cuenta como `fallback`. Un ajuste fallido también se sustituye, para que fallar no quite fechas difíciles de la comparación. En retorno, un ajuste fallido predice cero, que es la referencia, y también cuenta como `fallback`. Se publica además cuántas veces se sustituye la referencia. La banda es ancha a propósito: un récord de volatilidad, como el de marzo de 2020, no es un error.

EGARCH solo se evalúa a 1 sesión y con fórmula cerrada: a más plazo su varianza esperada puede ser infinita con errores t. HAR ya no usa su filtro propio de AC-06/1.

## Cuándo un modelo pasa a candidato

Debe cumplir las cuatro condiciones, para un mismo horizonte:

1. Menor pérdida que la referencia en el periodo principal, con p de Holm menor que 0.01 y asimetría de 3 o menos.
2. Diferencia media del mismo signo en el periodo reciente. Es una condición débil: sin efecto real se cumple la mitad de las veces.
3. Mejor que la referencia en al menos 2 de cada 3 activos.
4. Como máximo un 1 % de pronósticos inutilizables.

Ser candidato **no** valida el modelo ni cambia `model_status`. Solo justifica proponer una prueba final con las etiquetas selladas. Que ninguno pase también es un resultado, y no demuestra que los modelos sean iguales.

## Ejecución

```powershell
python export_adjusted_bars.py --feed sip --start 2016-01-04 --end 2026-09-19 --skip-refused --assets <los 34> --out <datos>
python validate_forecasts_extended.py --csv-dir <datos> --jobs 8 --out <salida>
```

Una sola ejecución. `protocol.json` se escribe antes de calcular, con los hash de los datos. La carpeta de salida no puede existir. Un fallo técnico permite repetir solo si se corrige el código, y se informa.

**Comprobación previa:** en series simuladas con dos niveles de volatilidad, donde GARCH debe ganar a EWMA, el estudio lo detecta. En los retornos simulados, sin nada que predecir, no encuentra ningún candidato.

## Resultado (27/12/2026)

Una sola ejecución, commit `56ada98`, protocolo `8394cefcca10`, 34 activos, ninguno excluido, 2693 sesiones. Última etiqueta: 2026-09-16.

**Ningún modelo de volatilidad supera a EWMA y ningún modelo de retorno supera a predecir cero, según las reglas fijadas.** Los únicos candidatos son EWMA frente a la persistencia, a 5 y 10 sesiones.

Volatilidad frente a EWMA, periodo principal. Una diferencia negativa favorece al modelo:

| Horizonte | Modelo | Diferencia de QLIKE | IC 99 % | p de Holm | Activos a favor |
|---|---|---|---|---|---|
| 1 | GARCH | −0.016 | −0.072 a 0.040 | 1 | 59 % |
| 1 | EGARCH | −0.021 | −0.074 a 0.031 | 1 | 82 % |
| 5 | GARCH | −0.043 | −0.098 a 0.013 | 0.51 | 82 % |
| 5 | GJR-GARCH | −0.038 | −0.099 a 0.023 | 0.83 | 85 % |
| 10 | GARCH | −0.055 | −0.128 a 0.018 | 0.52 | 82 % |
| 10 | GJR-GARCH | −0.049 | −0.124 a 0.026 | 0.83 | 82 % |
| 20 | GARCH | −0.091 | −0.232 a 0.051 | 0.83 | 85 % |
| 20 | GJR-GARCH | −0.078 | −0.199 a 0.042 | 0.83 | 88 % |

HAR (en todos los plazos) y GJR-GARCH a 1 sesión tampoco superan a EWMA (p de Holm 1).

EWMA frente a la persistencia de 20 sesiones, periodo principal:

| Horizonte | Diferencia de QLIKE | IC 99 % | p de Holm | Asimetría | Activos a favor | Candidato |
|---|---|---|---|---|---|---|
| 1 | −0.056 | −0.111 a −0.002 | 0.016 | −3.3 | 94 % | No: indicio |
| 5 | −0.066 | −0.105 a −0.027 | 0.0006 | 0.2 | 100 % | **Sí** |
| 10 | −0.072 | −0.117 a −0.028 | 0.0006 | 1.2 | 100 % | **Sí** |
| 20 | −0.065 | −0.158 a 0.028 | 0.058 | 12.2 | 100 % | No |

- **Retornos:** el p de Holm es 1 en las 16 comparaciones, en el periodo principal.
- **GARCH en el periodo reciente:** a 5, 10 y 20 sesiones su pérdida es menor que la de EWMA con p de Holm menor que 0.01; también GJR-GARCH a 10 y 20. Es una pista, no una prueba: ese periodo no decide, parte de él ya se había puntuado y el principal no lo confirma.
- **Pronósticos inutilizables:** EGARCH 0.76 %, la mayoría en TLT y en 2018; HAR menos del 0.2 %, sobre todo en abril de 2020; el resto, ninguno.
- Los intervalos no están corregidos por comparaciones múltiples; los p de Holm sí.

**Qué significa.** EWMA es la referencia simple que hay que superar. GARCH y EGARCH siguen como candidatos sin validar y `model_status` no cambia. "Sin diferencia clara" no demuestra que GARCH y EWMA sean iguales.

**Prueba final.** Con el mismo mínimo de este protocolo, todavía no es posible: entre el 2026-09-18 y hoy hay unas 70 sesiones selladas, unas 14 decisiones, y hacen falta 30 fechas independientes. A 5 sesiones eso exige unas 150 sesiones, hacia finales de abril de 2027; a 10, el doble, hacia finales de noviembre de 2027. Las etiquetas siguen selladas.

**Desviación.** `decisions.csv` trae 36 filas en vez de 33. Cuando ningún ajuste EGARCH convergía, el código añadía también filas a 5, 10 y 20 sesiones, que el protocolo no evalúa (14 casos, TLT e IWM). Quitarlas no cambia ninguna cifra, lectura ni candidato. Corregido después del resultado; no se repitió la ejecución.

### Las 33 comparaciones

Agregados de `decisions.csv`. Una diferencia negativa favorece al modelo; en negrita, los candidatos. El p de Holm, la asimetría, los activos a favor y los pronósticos sustituidos son del periodo principal, que es el único que decide.

Volatilidad frente a EWMA (diferencia de QLIKE):

| h | Modelo | Diferencia | Sin feb–jun 2020 | Reciente | p de Holm | Asimetría | Activos a favor | Sustituidos |
|---|---|---|---|---|---|---|---|---|
| 1 | EGARCH | −0.021 | −0.008 | −0.030 | 1 | −2.4 | 82 % | 0.76 % |
| 1 | GARCH | −0.016 | −0.002 | −0.019 | 1 | −2.1 | 59 % | 0.00 % |
| 1 | GJR-GARCH | −0.008 | 0.010 | −0.008 | 1 | 0.6 | 65 % | 0.00 % |
| 1 | HAR | 0.016 | 0.036 | 0.031 | 1 | 0.6 | 29 % | 0.03 % |
| 5 | GARCH | −0.043 | −0.027 | −0.044 | 0.51 | −3.1 | 82 % | 0.00 % |
| 5 | GJR-GARCH | −0.038 | −0.025 | −0.042 | 0.83 | −0.0 | 85 % | 0.00 % |
| 5 | HAR | 0.002 | −0.006 | −0.032 | 1 | 1.7 | 44 % | 0.13 % |
| 10 | GARCH | −0.055 | −0.032 | −0.051 | 0.52 | −3.1 | 82 % | 0.00 % |
| 10 | GJR-GARCH | −0.049 | −0.029 | −0.049 | 0.83 | −3.8 | 82 % | 0.00 % |
| 10 | HAR | 0.015 | −0.014 | −0.039 | 1 | 10.3 | 38 % | 0.18 % |
| 20 | GARCH | −0.091 | −0.042 | −0.063 | 0.83 | −9.0 | 85 % | 0.00 % |
| 20 | GJR-GARCH | −0.078 | −0.039 | −0.063 | 0.83 | −7.0 | 88 % | 0.00 % |
| 20 | HAR | −0.005 | −0.026 | −0.043 | 1 | 3.2 | 47 % | 0.17 % |

EWMA frente a la persistencia (diferencia de QLIKE):

| h | Modelo | Diferencia | Sin feb–jun 2020 | Reciente | p de Holm | Asimetría | Activos a favor | Sustituidos |
|---|---|---|---|---|---|---|---|---|
| 1 | EWMA | −0.056 | −0.065 | −0.087 | 0.016 | −3.3 | 94 % | 0.00 % |
| 5 | **EWMA** | −0.066 | −0.077 | −0.077 | 0.0006 | 0.2 | 100 % | 0.00 % |
| 10 | **EWMA** | −0.072 | −0.085 | −0.076 | 0.0006 | 1.2 | 100 % | 0.00 % |
| 20 | EWMA | −0.065 | −0.096 | −0.088 | 0.058 | 12.2 | 100 % | 0.00 % |

Retorno frente a cero (diferencia de error cuadrático, en millonésimas):

| h | Modelo | Diferencia | Sin feb–jun 2020 | Reciente | p de Holm | Asimetría | Activos a favor | Sustituidos |
|---|---|---|---|---|---|---|---|---|
| 1 | AutoReg | −3.7 | 2.8 | 0.1 | 1 | −7.2 | 71 % | 0.00 % |
| 1 | hist_mean | −2.2 | −2.0 | −1.6 | 1 | 0.2 | 85 % | 0.00 % |
| 1 | kalman_level | −4.0 | 1.0 | 2.0 | 1 | −7.3 | 65 % | 0.00 % |
| 1 | kalman_trend | −4.1 | 0.3 | 0.7 | 1 | −5.1 | 71 % | 0.00 % |
| 5 | AutoReg | 29.5 | −0.3 | −0.0 | 1 | 5.1 | 26 % | 0.00 % |
| 5 | hist_mean | 1.7 | 1.9 | −10.2 | 1 | 1.2 | 29 % | 0.00 % |
| 5 | kalman_level | −5.5 | −5.9 | 4.0 | 1 | −0.2 | 71 % | 0.00 % |
| 5 | kalman_trend | 61.2 | 11.1 | 0.2 | 1 | 12.9 | 24 % | 0.00 % |
| 10 | AutoReg | 61.4 | 11.8 | −30.6 | 1 | 3.2 | 32 % | 0.00 % |
| 10 | hist_mean | 5.4 | 7.1 | −45.5 | 1 | 0.9 | 38 % | 0.00 % |
| 10 | kalman_level | −5.3 | −11.7 | 2.6 | 1 | −0.2 | 59 % | 0.00 % |
| 10 | kalman_trend | 207.7 | 54.2 | −12.8 | 1 | 11.6 | 18 % | 0.00 % |
| 20 | AutoReg | 162.3 | 84.5 | −173.3 | 1 | 1.8 | 24 % | 0.00 % |
| 20 | hist_mean | 34.3 | 47.0 | −187.8 | 1 | 1.1 | 35 % | 0.00 % |
| 20 | kalman_level | −3.2 | −8.9 | 18.1 | 1 | 0.6 | 44 % | 0.00 % |
| 20 | kalman_trend | 896.8 | 295.0 | −37.6 | 1 | 12.3 | 9 % | 0.00 % |

Fechas usadas y, entre paréntesis, independientes:

| Periodo | 1 | 5 | 10 | 20 |
|---|---|---|---|---|
| Principal | 287 (287) | 286 (286) | 285 (143) | 283 (71) |
| Principal sin feb–jun 2020 | 266 (266) | 264 (264) | 262 (131) | 258 (65) |
| Reciente | 151 (151) | 150 (150) | 149 (75) | 147 (37) |

**Sin febrero a junio de 2020** la ventaja media de GARCH y GJR-GARCH sobre EWMA se reduce a 5, 10 y 20 sesiones, así que parte de ella viene de esos meses. A 1 sesión GJR-GARCH pasa a ser peor que EWMA. La ventaja de EWMA sobre la persistencia se mantiene y aumenta en los cuatro plazos.
