# Resultados agregados de AC-06/2

Salida de la ejecución única del 27/12/2026 (commit `56ada98`). Lectura e interpretación: [PROTOCOLO_AC06_2.md](../../PROTOCOLO_AC06_2.md).

- `decisions.csv`, `protocol.json`, `run_metadata.json`: iguales a los originales salvo los saltos de línea. Con saltos CRLF dan el SHA256 de la tabla.
- `decisions.csv` conserva las 3 filas EGARCH sobrantes (5, 10 y 20 sesiones); no cuentan.
- `fit_status_summary.csv`: resumen por modelo, plazo y estado. El original tiene además el activo.

Estos archivos no contienen precios. Los siguientes quedan **solo en DESKTOP-EC1302N**, en `C:\dev\quant\results\ac06_2_sip`. `forecasts.csv` no debe publicarse: trae el retorno y la varianza reales por activo y fecha.

| Archivo | SHA256 del original |
|---|---|
| `forecasts.csv` (solo en el equipo) | `ab87405d4d375925340c2dbfa9cea283ab0e735b25177b96b0c2000edeef0089` |
| `comparisons.csv` (solo en el equipo) | `90ff4d8800f0fed80da7a7d8ff8fb37c254fa1246d1456c5d2bfc2e2f7aca389` |
| `scores.csv` (solo en el equipo) | `f62a5f24d28823124aeafa8d674b1a2523a13ac936a9b734b6b3191b6e1e717f` |
| `decisions.csv` | `221082c10f5a5458fece87737d3bbe2b5cb992f76868cdc95f7c8b69e3d3509a` |
| `protocol.json` | `d27cb755b16f379d00a06c1b00b7eba8f1735aea3900d27b3b50d73df54d3277` |
| `run_metadata.json` | `fcaf48f83f1231f6a6dedb658f20c93bf13002025bb60b113f1e1af0f99a35d3` |
