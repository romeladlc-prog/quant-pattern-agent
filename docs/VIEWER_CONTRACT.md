# Contrato del visor: `quant.viewer.snapshot/0.2.0`

Un snapshot es todo lo que el visor puede mostrar de un contexto en un instante `as_of`. Lo produce `src/viewer/snapshot.py`, lo valida `src/viewer/contract.py` y lo lee `poc/visual/src/api.ts`. Hoy solo existe con datos sintéticos.

## Regla temporal

Cada elemento lleva el segundo UTC en que se conoció. El cliente muestra un elemento solo si `known_at <= decision_at`, y la regla vale para velas, series, pivotes, historia de patrones y dibujos. En las barras ese instante es `available_at`.

Filtrar el snapshot completo en un instante da lo mismo que recalcular todo con los datos publicados hasta entonces. Lo comprueban `tests/test_viewer_snapshot.py` y la prueba en navegador "what the client filters equals what the engine computes".

`available_at` se lee del proveedor de barras y nunca se recalcula aquí:

| Marco | Publicación |
|---|---|
| 1Hour, 4Hour | cierre de la barra + demora del feed (15 min en SIP Basic) |
| 1Day, 1Week | 20:00 de Nueva York + demora (17:00 en cierres adelantados) |

`availability_basis` dice si ese instante se observó al descargar (`observed`) o se dedujo de la regla (`reconstructed`).

## Campos

| Campo | Contenido |
|---|---|
| `context` | `ticker`, `timeframe`, `session`, `feed`, `adjustment`, `as_of`, `source`, `currency`, `is_synthetic`, `calendar`, `availability_basis`, `data_version`, `adjustment_as_of` |
| `data_status` | `state` (`synthetic`, `current`, `stale`, `empty`), `last_available_at`, `complete_bars`, `partial_bars_excluded`, `unexplained_jumps` |
| `bars` | columnas de igual largo: `open_time`, `close_time`, `available_at`, `open`, `high`, `low`, `close`, `volume` |
| `price_adjustments[]` | operaciones societarias ya incorporadas a los precios anteriores: `type`, `known_at` y `split_ratio` |
| `series.<nombre>` | `label`, `unit`, `status`, `pane`, `producer` y `values`, un valor por barra; `null` significa no evaluable |
| `swings[]` | `open_time` del extremo, `known_at` de su confirmación, `kind`, `price`, `label` |
| `patterns[]` | un episodio con `timeline`: cada cambio de estado, puntaje o evidencia con su `known_at` |
| `models`, `warnings` | estado de cada modelo según `src/models/model_status.py` y avisos del ajuste |
| `content_hash`, `snapshot_id` | SHA-256 de las barras y del snapshot entero |

`score_kind` solo admite `convergence_score`. Mide evidencia presente y no es una probabilidad de acierto. `status` acompaña a cada resultado: `observed`, `descriptive`, `experimental`, `validated` o `not_evaluable`. Hoy ninguno es `validated`.

## API local

`python -m src.viewer.api` escucha en `127.0.0.1:8765`, solo lee y no maneja claves.

- `GET /api/v1/contexts`: activos, marcos y feeds, con el motivo de los que no están disponibles.
- `GET /api/v1/snapshot?ticker=&timeframe=&feed=&session=&adjustment=&as_of=`: un snapshot.

Los errores tienen la forma `{"error": {"code", "message"}}`. Los códigos son `unknown_context` y `feed_unavailable` (404), e `invalid_as_of`, `as_of_out_of_range` e `insufficient_history` (422). Pedir `iex` o `sip` responde 404; nunca se entregan datos sintéticos en su lugar.

## Conexión con el contrato de barras (#11)

`dataset_snapshot` recibe los `BarDataset` del PR #29 y produce este mismo snapshot. Rechaza series que no compartan activo, sesión, feed, ajuste, fuente y moneda (`mixed_sources`), y fechas posteriores a la descarga. La fecha de ajuste también debe coincidir. Las barras incompletas no llegan al motor y se cuentan en `partial_bars_excluded`.

Hay dos rechazos sobre precios que nadie vio en `as_of`:

- `adjusted_after_as_of`: los precios incluyen ajustes conocidos después. Si ajustó el proveedor, cuenta la fecha de descarga.
- `unadjusted_action`: una serie sin ajustar cruza un split u otra operación que cambia las unidades. Por eso la tabla de operaciones de #12 es obligatoria, aunque esté vacía. Los dividendos en efectivo se admiten. También se rechaza una serie que dice estar ajustada y conserva el salto: porque la operación se conoció después del ajuste, o porque el precio cae más de la mitad de lo que indica el ratio. Este contraste no distingue splits menores de 3:2.

`price_adjustments` solo declara operaciones conocidas y vigentes en la fecha de ajuste. Un salto entre barras de 1,8 veces o más sin operación en la tabla no se rechaza, porque puede ser real. Queda en `data_status.unexplained_jumps` y el visor lo avisa.

El replay puede retroceder a antes de un split que el snapshot ya incorpora. En ese caso el visor lo avisa y muestra el cierre que se veía entonces.

La prueba `test_filtering_equals_recomputing_with_the_bar_contract` aplica la regla temporal sobre ese contrato con feriados, cierres adelantados y bloques cortos. Se omite mientras `src/data/bar_contract.py` no esté en la rama. Necesita también el cambio de `src/patterns/evidence.py` del PR #29, que une los marcos de contexto por `available_at`.

`state` es `stale` cuando la última barra se publicó hace más de 4 días, u 11 en 1Week. Es un margen que cubre un fin de semana largo, no una consulta al calendario.

## Pendiente

- Servir `iex` y `sip` desde la API cuando se apruebe la fuente de datos (#10, #12).
- Repetir la prueba temporal con datos reales descargados.
