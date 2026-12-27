# TalyxTerminal: qué se reutiliza y qué no

Origen: https://github.com/TalyxTerminal/TalyxTerminal, commit `d24906dfe47a4798a931ce7824e06b8b2844c7d5`, Apache-2.0 (`LICENSE` y `NOTICE` en esta carpeta). No se copió ningún archivo completo.

| Origen | Destino en Quant | Método | Cambios |
|---|---|---|---|
| `modules/market/backend/sources/alpaca.py`, `code_history` | `symbol_on` y `normalize_actions` en `src/data/corporate_actions.py` | Adaptación | El cambio de ticker rige desde las 00:00 de Nueva York de `process_date`. Usa el SDK de Alpaca en vez del cliente HTTP propio. |
| `modules/market/backend/identity.py`, reglas de códigos reutilizados | `symbol_on` | Adaptación | Un ticker reasignado a otra empresa produce un error, no una serie mezclada. Sin SQLite ni búsqueda. |
| `modules/market/backend/sources/alpaca.py`, límites medidos (200/min, 2016-01-04, SIP con 15 min) | `src/data/alpaca_client.py` | Referencia | Contrastados con la documentación de Alpaca. Inicio en 2016 y rechazo de SIP reciente comprobados con la cuenta de Romel. |
| `modules/quant/backend/freeze_store.py`, `apply_adjustment_factors` | `adjust_as_of` en `src/data/corporate_actions.py` | Referencia | Misma aritmética de factores. No se adopta `knownAt` ausente = 0 ni el ajuste hasta el final del congelado: solo cuentan las acciones vigentes en `decision_at`. |
| `tests/unit/test_market_trading_dates.py`, cierre previo del dividendo | `adjust_as_of` y su prueba | Adaptación | El dividendo exige el cierre RAW de la sesión inmediatamente anterior. |
| `tests/unit/test_market_bar_grid.py` y `test_market_sources.py` | `tests/test_talyx_adapted.py` | Adaptación | Casos de medio día, barra diaria, primer intervalo y FB/META contra el contrato de Quant. |
| `exchange_calendars` (elección de `calendars.py`) | `src/data/market_calendar.py` | Dependencia | Se usa la biblioteca directamente (Apache-2.0). `calendars.py` depende de `talyx_sdk`, cubre otros mercados y fija el post-market en 20:00 también en cierres tempranos. |

Descartado: `bar_grid` y `bar_gaps.py` (acoplados a `talyx_sdk` y a varios mercados) y la grabación `renames.json` (datos del proveedor).

Diferencia de criterio: Talyx publica la barra diaria 15 minutos después de las 16:00 ET. Quant espera al fin del post-market, porque Alpaca documenta que el horario extendido actualiza el volumen diario.
