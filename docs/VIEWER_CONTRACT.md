# Contrato del visor: `quant.viewer.snapshot/0.1.0`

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
| `context` | `ticker`, `timeframe`, `session`, `feed`, `adjustment`, `as_of`, `source`, `currency`, `is_synthetic`, `calendar`, `availability_basis`, `data_version` |
| `data_status` | `state` (`synthetic`, `current`, `stale`, `empty`), `last_available_at`, `complete_bars`, `partial_bars_excluded` |
| `bars` | columnas de igual largo: `open_time`, `close_time`, `available_at`, `open`, `high`, `low`, `close`, `volume` |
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

## Pendiente al conectar datos reales

- Leer `BarDataset` y `BarMeta` del contrato de datos (#10 a #12) en lugar de `fixtures.py`.
- El motor une los marcos de contexto por `close_time`, no por `available_at`. Con los datos sintéticos la paridad se cumple porque las entradas ya llegan recortadas en `as_of`. Con datos reales hay que repetir esa prueba antes de aceptar el visor, sobre todo en 1H y 4H.
- `current` y `stale` están definidos, pero todavía no hay una regla que decida cuándo un dato quedó desactualizado.
