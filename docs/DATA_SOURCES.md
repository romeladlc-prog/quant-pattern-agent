# Fuentes de datos y disponibilidad

| Fuente | Dato | Frecuencia | Timestamp y `available_at` | Riesgo / límite |
|---|---|---|---|---|
| Alpaca Historical Bars | OHLCV de acciones y QQQ; RAW y NORMALIZED | 15Min, 1Hour, 4Hour, 1Day, 1Week según consulta | `timestamp` UTC de barra; contexto diario disponible a las 16:30 ET de la sesión | Feed según `ALPACA_DATA_FEED` (SIP por defecto desde el 2026-12-26, por decisión de Romel). IEX solo incluye operaciones de IEX: volumen bajo, aperturas/cierres ruidosos, gaps inflados. Ajustes corporativos requieren revisión. |
| Cboe VIX histórico | Cierre VIX | Diario | Fecha de sesión; `available_at` conservador a las 20:00 ET | No incluye estructura de futuros ni put/call ratio. |
| FRED/ALFRED | WALCL, WRESBAL, WDTGAL, RRPONTSYD, SOFR, DGS2, DGS10, BAMLH0A0HYM2 | Semanal o diario | `observation_date`; con clave, `release_date` del vintage y uso desde 00:00 UTC del día siguiente | CSV público refleja revisiones actuales y **no** es apto para backtest histórico. |
| Alpaca News | Titular, resumen, fuente y fechas | Por artículo | `created_at` como publicación; `updated_at` como disponibilidad conservadora del texto actual | Léxico de titulares ingleses tiene poca cobertura y no representa sentimiento completo. |
| Cesta fija de breadth | Diez acciones Alpaca: AAPL, MSFT, NVDA, AMZN, META, GOOGL, GOOG, AVGO, TSLA, AMD | Diario | Tras cierre, 16:30 ET | No es el Nasdaq 100 completo; sesgo de supervivencia histórico. |

La liquidez del activo (`dollar_volume`, `relative_volume`, Amihud y gap) se deriva de OHLCV; no es una fuente macro. Turnover queda faltante sin acciones en circulación fechadas. VIX term structure y put/call ratio quedan faltantes. Para detalles de unidades, fórmula de liquidez neta y desfases, véase [PHASE5_SOURCES.md](../PHASE5_SOURCES.md).

Las fuentes originales documentadas por el proveedor son [Alpaca Historical API](https://docs.alpaca.markets/us/docs/historical-api), [Cboe VIX Historical Data](https://www.cboe.com/tradable_products/vix/vix_historical_data) y [FRED/ALFRED API](https://fred.stlouisfed.org/docs/api/fred/).

## Contrato de barras V2

Las barras nuevas se obtienen con `download_dataset`; los campos se describen en `src/data/bar_contract.py`. `download_historical_bars` sigue disponible para los validadores existentes: respeta feriados y cierres tempranos, y una semana solo es completa si están las barras de todas sus sesiones. No informa `available_at`, así que no controla el retraso de publicación.

| Serie | `available_at` |
|---|---|
| Intradía | cierre del bloque + retraso del feed (SIP Basic 15 min, IEX 0) + 1 min de margen |
| 1Day, 1Week | fin del post-market (20:00 ET; 17:00 ET en cierre temprano) + el mismo retraso y margen |

La regla diaria se debe a que Alpaca documenta que las operaciones de horario extendido actualizan el volumen de la barra diaria ([Market Data FAQ](https://docs.alpaca.markets/us/docs/market-data-faq)). Para historia ya publicada, la disponibilidad es una reconstrucción (`availability_basis="reconstructed"`), no una observación.

Alpaca puede listar dos veces un mismo dividendo (QQQ, ex-date 2022-09-19). El ajuste cuenta una sola vez los importes iguales de una misma ex-date y avisa. Límite: los importes distintos se suman, así que una corrección publicada como segundo registro se sumaría al importe original. El ajuste solo por splits no revisa los dividendos.

`download_actions` recorre todas las páginas: con su límite predeterminado, el SDK de Alpaca se detiene en 1.000 acciones sin avisar. También conserva los tipos que el SDK omite, como las distribuciones de ganancias de capital: estas impiden calcular el retorno total, no el ajuste por splits. Con 34 activos reales desde 2016 (commit `8117eff`), la consulta conjunta y la consulta activo por activo dieron las mismas 1.384 acciones.

Limitaciones: Alpaca no informa cuándo se anunció una acción corporativa, así que se usa la ex-date. El calendario es el conocido hoy: el cierre del 09/01/2025 no se sabía con meses de antelación. No hay cobertura verificada de deslistados, por lo que todo universo debe declarar su sesgo.

### Acceso comprobado con la cuenta de Romel (2026-12-26, hora de Lima)

`validate_alpaca_access.py` en el commit `246ebbc`, Python 3.12.10 y alpaca-py 0.45.0: 12 de 12 comprobaciones correctas.

- **SIP histórico:** disponible; la primera barra diaria de SPY es del 2016-01-04. Una consulta que incluía la última hora fue rechazada (HTTP 403). El límite exacto de 15 minutos procede de la [documentación](https://docs.alpaca.markets/us/docs/about-market-data-api), no de esta prueba.
- **Paginación:** 48.170 barras de 15 minutos sin duplicados, en 64 llamadas.
- **Splits de 2024 en NVDA y AVGO:** `adjust_as_of` coincide con el ajuste de Alpaca con una diferencia máxima de 0,44 puntos básicos en el cierre.

Diferencias entre IEX y SIP en SPY, NVDA y AVGO (500 barras 1Day y 1.118 de 15Min por activo, con las mismas barras en ambos feeds):

| Medida | 1Day | 15Min |
|---|---|---|
| Diferencia mediana del cierre, puntos básicos | 1,0 a 2,3 | 0,3 a 0,9 |
| Volumen IEX / SIP, mediana | 2,0 % a 2,8 % | 3,5 % a 4,5 % |
| ATR14 IEX / SIP, mediana | 0,989 a 0,993 | 0,947 a 0,973 |
| Coincidencia de pivotes (Jaccard) | 0,95 a 0,99 | 0,92 a 0,95 |

Los gaps diarios son casi los mismos en ambos feeds (NVDA: 438 en IEX y 442 en SIP). En estos tres activos, el exceso de gaps no se explica por IEX, sino que apunta al umbral del detector. Son activos muy líquidos: el resultado no se extiende a los demás sin medirlo.

### Dividendos y cambios de ticker comprobados con datos reales (2026-12-26, hora de Lima)

`validate_corporate_actions.py` en el commit `ec348c3`, con SIP diario del 2021-01-04 al 2026-09-18. El informe no contiene precios ni importes.

**Dividendos.** Se compara, en cada ex-date, el salto de `adjust_as_of(dividends=True)` con el de la serie `all` de Alpaca. Alpaca redondea al centavo, así que un dividendo muy pequeño no se puede contrastar: si faltara, la prueba no lo notaría. De 210 ex-dates con dividendo o split, 189 son evaluables y 187 de ellas coinciden dentro del redondeo.

| Activo | Ex-dates | Evaluables | Error mínimo detectable, mediana (máximo), % del ajuste |
|---|---|---|---|
| SPY | 23 | 23 | 0,65 (0,88) |
| COST, con un dividendo especial | 24 | 24 | 1,07 (1,68) |
| JPM | 23 | 23 | 1,10 (1,44) |
| XOM | 23 | 23 | 1,28 (1,62) |
| MSFT | 23 | 23 | 1,50 (2,15) |
| QQQ | 23 | 23 | 1,92 (4,84) |
| AVGO, con un split | 23 | 23 | 2,36 (3,39) |
| KO | 23 | 23 | 2,47 (3,00) |
| NVDA, con dos splits | 25 | 4 | 2,25 (4,87) |

En NVDA, 21 dividendos quedan sin contrastar. En las dos fechas que difieren, la lista de dividendos de Alpaca coincide con el importe publicado y la que falla es su serie ajustada:

| Ex-date | Lista de Alpaca / publicado | Serie ajustada de Alpaca / publicado | Causa |
|---|---|---|---|
| QQQ 2022-09-19 | 1,00 (dos filas iguales) | 2,00 | Descuenta el dividendo dos veces: 18 puntos básicos en todo el historial anterior |
| SPY 2026-03-20 | 1,00 | 1,017 | Descuenta un 1,7 % de más: 0,5 puntos básicos; causa desconocida |

Los importes publicados proceden de [stockanalysis.com](https://stockanalysis.com/etf/spy/dividend/) y [digrin.com](https://www.digrin.com/stocks/detail/QQQ/), no del emisor. Conclusión: usar RAW con `adjust_as_of`, no las series ajustadas del proveedor.

**Cambios de ticker.** En FB→META, ANTM→ELV, VIAC→PARA y SQ→XYZ, la fecha listada, `symbol_on` y las barras coinciden. Dos advertencias:

- **Tickers reutilizados.** PARA fue Paramount hasta agosto de 2025 y desde el 2026-08-07 es la antigua BNZI. Pedir PARA hoy devuelve el historial de BNZI, sin aviso. Para una empresa que ya no cotiza hay que fijar la misma fecha en `download_dataset(asof=...)` y en `symbol_on(as_of=...)`.
- **`asof="-"`** devuelve lo que cotizó con ese ticker, sea de quien sea. En META hay barras de otro activo hasta el 2022-06-08, aunque su cambio a METV figura el 2022-01-31. No se ha identificado de quién son.

Sin comprobar: distribuciones de ganancias de capital, escisiones, activos poco líquidos y cobertura general de deslistados.

### Derechos de uso de los datos de Alpaca (lectura del 2026-12-26, hora de Lima)

Se leyó el texto completo de los tres contratos. No es asesoría legal.

| Documento | Qué dice |
|---|---|
| [Customer Agreement](https://files.alpaca.markets/disclosures/library/AcctAppMarginAndCustAgmt.pdf) (V26.2026.07), sección 30 | No reproducir, distribuir, vender ni explotar comercialmente los datos sin permiso escrito de Alpaca. No menciona el almacenamiento propio ni el aprendizaje automático. |
| [Terms and Conditions](https://files.alpaca.markets/disclosures/library/TermsAndConditions.pdf) (sin fecha; archivo de 2021) | Uso personal y no comercial. No copiar el contenido a otro medio para publicarlo o distribuirlo. |
| [Master Market Data Services User Agreement](https://files.alpaca.markets/disclosures/library/Alpaca+-+Market+Data+-+Master+Services+Agreement.pdf) (2026-10-19) | No redistribuir datos, tampoco derivados o retrasados (1, 6(b) y 9(a)). Los análisis, modelos y señales propios se pueden usar si no contienen los datos ni permiten recalcularlos (1 y 6(c)). Al terminar, borrar los datos en 5 días hábiles, copias históricas incluidas (20(d)). **No usar los datos para entrenar, ajustar o evaluar un «AI Tool» sin permiso expreso (9(i)); la definición incluye modelos de aprendizaje automático, modelos de lenguaje y agentes, propios o de terceros (1). La misma cláusula prohíbe ofrecer los datos a través de una interfaz para máquinas (por ejemplo, un servidor MCP) o a un «AI Tool» que pueda conservarlos, entrenarse con ellos o usarlos para sus propios fines.** |
| [Soporte de Alpaca](https://alpaca.markets/support/redistribute-alpaca-api) | No se pueden redistribuir los datos de la API. |
| [Foro de Alpaca](https://forum.alpaca.markets/t/sip-data-collection/19863) (2026-10-15) | El usuario `Dan_Whitnable_Alpaca` responde que sí a guardar datos en local para investigación, backtesting e informes, con uso personal y no comercial. Es una respuesta informal, no un permiso contractual. |

**Qué contrato se aplica.** Según la sección 2(b) del Master Agreement, los datos recibidos a través de una cuenta de corretaje, plan Basic incluido, siguen bajo los contratos de esa cuenta hasta que Alpaca avise de lo contrario. Una cuenta solo de datos sí queda bajo el Master Agreement. Los textos no aclaran el caso de una cuenta que solo opera en simulación. El tipo de cuenta del proyecto está pendiente de confirmar.

Reglas del proyecto mientras tanto:

- RAW y barras derivadas se guardan solo en local (`data_store/`), fuera de Git. No se publican, tampoco en capturas o fixtures con precios reales.
- Se publican solo resultados agregados de los que no se puedan recalcular los precios.
- El uso de datos de Alpaca para entrenar o evaluar modelos de aprendizaje automático (#22, #24) queda pendiente de saber qué contrato rige. El texto no aclara si la prohibición alcanza a modelos estadísticos como HMM o GARCH.
- Los agentes de IA del proyecto trabajan con resultados agregados y no leen ni imprimen barras o precios de Alpaca hasta saber qué contrato rige.

El 2026-12-26 se revisaron los archivos de todas las ramas y PR, su historial, y los issues y comentarios: no se encontraron barras ni precios de Alpaca.
