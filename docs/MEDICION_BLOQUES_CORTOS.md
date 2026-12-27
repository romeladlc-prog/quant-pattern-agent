# Medición de los bloques cortos de 4H y 1H (diseño, sin ejecutar)

**Estado:** diseñada y en pausa. No se ha descargado ni medido nada. Los scripts nunca se han ejecutado ni probado.

## Problema

La sesión regular (9:30 a 16:00) no se divide en bloques iguales. El último bloque de cada día queda corto y `is_complete` lo excluye. Los patrones no ven la tarde: en 4H falta 13:30–16:00 y en 1H, 15:30–16:00 (hora de Nueva York).

El contrato de datos ya distingue `short_block` (completo, pero corto por el fin de la sesión) de `missing_slots` (faltan datos).

## Qué se compara

| Opción | Barras que entran en el análisis |
|---|---|
| `base` | Solo `is_complete`, como hoy |
| `short` | `quality_flag` igual a `ok` o `short_block` |

Mismos datos SIP ajustados, fechas y argumentos. Activos: ARM, NVDA, AMD, AVGO y QQQ. Los datos de 1Day no cambian.

## Pasos

1. Exportar 4H y 1H una sola vez y escribir las dos versiones (`blocks_export.py`). Comprobar que `base` coincide con los datos ya usados.
2. Ejecutar `validate_patterns_adjusted.py` con cada versión (`blocks_run.py base` y `blocks_run.py short`). Las dos deben pasar la prueba de causalidad.
3. Comparar los episodios: cuántos aparecen, desaparecen o cambian de trayectoria.
4. Comparar por tipo de bloque la volatilidad, el rango y el volumen (`blocks_stats.py`). Mezclar duraciones altera el ATR, el volumen relativo y la volatilidad por barra.
5. Contar cuánta historia queda antes del primer ajuste de los modelos de régimen.

Esta medición muestra el efecto de cada opción, no cuál es más útil para predecir.

## Reglas acordadas con el trabajo de datos

- `is_complete` no cambia. Quien quiera los bloques cortos los acepta mediante `quality_flag`.
- Las horas de cierre y de disponibilidad de los bloques cortos ya son correctas.
- Alternativa sin medir: dos bloques iguales de 3 h 15 min.

## Antes de retomarla

- Aclarar qué usos permite el contrato de datos de Alpaca según el tipo de cuenta de Romel. La medición vuelve a ajustar modelos de régimen con esos datos.
- Después de medir, Romel elige la opción. Hasta entonces el comportamiento no cambia.
