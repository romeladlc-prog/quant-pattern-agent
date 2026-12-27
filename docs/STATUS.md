# Estado — Quant V2

Corte: 27/12/2026 UTC (26/12 en Lima). Lo edita solo el coordinador. GitHub prevalece si hay diferencias.

- OWNER: Romel. Ejecutor: Claude (issue #6, comentario 8106969953). Repositorio público, cero nuevas suscripciones, sin órdenes reales.
- Primera prioridad: reutilizar antes de desarrollar ([ARRANQUE_REUTILIZACION.md](ARRANQUE_REUTILIZACION.md)). Registro en [INDICE_REUTILIZACION.md](INDICE_REUTILIZACION.md).
- Línea base, orden de integración y conflicto conocido: [LINEA_BASE_V2.md](LINEA_BASE_V2.md).

## Ramas y PR

| PR | SHA revisado | Contenido | Dictamen o pendiente |
|---|---|---|---|
| main | `eee8c43` | Fases 1 a 7 | — |
| #4 | `875b66b` | Fallo de prefijo | Conforme. Ver antes la repetición con precios ajustados (#13) |
| #5, sobre #4 | `5f89ac6` | HMM2/Markov2 | Conforme con observaciones: D1 y D2 |
| #7 | `3b3d2eb` | Plan y configuración de agentes | Aceptación de Romel |
| #28 | `b6f79a3` | Visor inicial y purga | Purga conforme; el visor lo sustituye #33 |
| #29 | `6173d53` | Datos point-in-time y Alpaca SIP, probado con la cuenta real | Conforme. Falta aplicar SIP por defecto |
| #31, sobre #5 | `c1a13cb` | Pronósticos futuros y snapshots causales, con primera ejecución real | Conforme |
| #33, sobre #28 | `f507a34` | Visor: tres vistas activas y cinco pendientes | C7 parcial: cerrar antes de conectar datos reales |
| #30, sobre #28 | `7879e8d` | Qlib frente a scikit-learn: no adoptar | Conforme |
| #32, sobre #7 | `45e821e` | Línea base, índice y estado | Conforme. Después solo cambia documentación |

## Frentes activos

| Frente | Issues | Rama |
|---|---|---|
| Infraestructura y coordinación | #6, #9 | `claude/project-thread-7eopn5` |
| Validación científica | #13, #14, #16 | `claude/project-thread-u73y2b` (PR #31) |
| Datos Alpaca SIP | #10, #11, #12 | `claude/project-thread-x92efh` (PR #29) |
| Visor profesional | #20 | `claude/project-thread-l530g6` (PR #33) |
| Qlib, prueba aislada | #22, #24 | `claude/project-thread-i3ubm8` (PR #30) |
| Auditoría independiente | #8 | Hilo "Auditar los avances de Quant V2", dictamen publicado |

Modelos comprobados el 27/12/2026: el alias `opus` ejecuta `claude-opus-5-6` y `haiku` ejecuta `claude-haiku-5-5`, según el identificador que informa cada agente. Las siete definiciones de `.claude/agents/` cargan en Claude Code. Se lanzaron dos: `quant-lector` informó Haiku 5.5 y `quant-auditor-calidad`, Opus 5.6. Las otras cinco usan el mismo alias `opus` y no se han lanzado.

## Bloqueantes

- [Auditoría independiente, segunda revisión](https://github.com/romeladlc-prog/quant-pattern-agent/issues/8#issuecomment-8108346538): cerrados C1 a C6, C8 y C9. Quedan C7 (#33), y D1 y D2 (#5).
- Fusión: ningún PR tiene autorización de Romel. El dictamen no la sustituye.
- D2 y #4: `validate_patterns.py` y `validate_regime_reproducibility.py` descargan RAW y no detectan splits.
- Macro sin probar: falta `FRED_API_KEY`.
- Las ejecuciones reales se hacen en el equipo de Romel; la nube no tiene credenciales.
- #16 tiene una base sintética en #31; su cierre espera a #11 y #13. El ML real espera datos aptos.

## Próximo paso

1. Cerrar C7 en #33, y D1 y D2 para #5.
2. Terminar la repetición de #4 con precios ajustados (#13).
3. Pedir a Romel la decisión de fusión, en el orden de [LINEA_BASE_V2.md](LINEA_BASE_V2.md).

Decidido por Romel: SIP es la fuente predeterminada de los datos históricos (27/12/2026 UTC); lo aplica el hilo de datos. Pendiente de Romel: licencia propia del repositorio (#8).
