# Protocolo AC-06/2: pronósticos con más activos e historia (#14)

**Fijado y publicado antes de descargar los datos y de calcular ningún pronóstico.** Código: `validate_forecasts_extended.py`. Las reglas son candidatas: falta que Romel las ratifique. Si algo cambia después de ver resultados, será otro protocolo (AC-06/3) y se dirá.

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
| Mínimo | 20 activos utilizables; con menos, no se ejecuta |

ARM no entra: cotiza desde 2023. El universo son empresas grandes hoy, así que tiene **sesgo de supervivencia**: los resultados no valen para empresas que cayeron o desaparecieron.

## Periodos

- **Principal ("unseen"):** etiquetas que terminan antes del 2023-09-14. Aquí decide el estudio.
- **Reciente ("recent"):** decisiones desde el 2023-09-14. Ya se puntuó con 5 de los activos en 4.1 y AC-06/1, así que solo sirve para comprobar que el signo se mantiene.
- Una etiqueta que cruza la frontera no entra en ninguno.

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
- Con menos de 30 fechas independientes el resultado es `insufficient_sample`.

## Pronósticos de varianza inutilizables

La regla es igual para todos los modelos. Un pronóstico no se usa si no es finito, es menor que el 1 % de la media o supera 10 veces el máximo de la varianza a h sesiones vista en el entrenamiento. Se sustituye por la media histórica y se cuenta como `fallback`. Un ajuste fallido también se sustituye, para que fallar no quite fechas difíciles de la comparación. La banda es ancha a propósito: un récord de volatilidad, como el de marzo de 2020, no es un error.

EGARCH solo se evalúa a 1 sesión y con fórmula cerrada: a más plazo su varianza esperada puede ser infinita con errores t. HAR ya no usa su filtro propio de AC-06/1.

## Cuándo un modelo pasa a candidato

Debe cumplir las cuatro condiciones, para un mismo horizonte:

1. Menor pérdida que la referencia en el periodo principal, con p de Holm menor que 0.01.
2. Diferencia media del mismo signo en el periodo reciente.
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
