# Fuentes de datos y disponibilidad

| Fuente | Dato | Frecuencia | Timestamp y `available_at` | Riesgo / límite |
|---|---|---|---|---|
| Alpaca Historical Bars | OHLCV de acciones y QQQ; RAW y NORMALIZED | 15Min, 1Hour, 4Hour, 1Day, 1Week según consulta | `timestamp` UTC de barra; contexto diario disponible a las 16:30 ET de la sesión | Feed según `ALPACA_DATA_FEED` (IEX por defecto). IEX solo incluye operaciones de IEX: volumen bajo, aperturas/cierres ruidosos, gaps inflados. Ajustes corporativos requieren revisión. |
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

Limitaciones: Alpaca no informa cuándo se anunció una acción corporativa, así que se usa la ex-date. El calendario es el conocido hoy: el cierre del 09/01/2025 no se sabía con meses de antelación. No hay cobertura verificada de deslistados, por lo que todo universo debe declarar su sesgo.

Alpaca Basic según su documentación, sin comprobar todavía con la cuenta de Romel: historia desde 2016, 200 llamadas por minuto y SIP salvo los últimos 15 minutos ([About Market Data API](https://docs.alpaca.markets/us/docs/about-market-data-api)). Los permisos de almacenamiento y redistribución siguen sin verificar: RAW se guarda solo en `data_store/`, fuera de Git, y no se publica.
