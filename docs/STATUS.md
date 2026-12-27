# Estado — Quant V2

Corte: 27/12/2026 UTC (26/12 en Lima). Lo edita solo el coordinador. GitHub prevalece si hay diferencias.

- OWNER: Romel. Ejecutor: Claude (issue #6, comentario 8106969953). Repositorio público, cero nuevas suscripciones, sin órdenes reales.
- Primera prioridad: reutilizar antes de desarrollar ([ARRANQUE_REUTILIZACION.md](ARRANQUE_REUTILIZACION.md)). Registro en [INDICE_REUTILIZACION.md](INDICE_REUTILIZACION.md).
- Línea base, orden de integración y conflicto conocido: [LINEA_BASE_V2.md](LINEA_BASE_V2.md).

## Ramas y PR

| PR | SHA | Contenido | Le falta |
|---|---|---|---|
| main | `eee8c43` | Fases 1 a 7 | — |
| #4 | `875b66b` | Fallo de prefijo | Validación real |
| #5, sobre #4 | `5f89ac6` | HMM2/Markov2 | Validación real |
| #7 | `3b3d2eb` | Plan y configuración | Revisión independiente |
| #28 | `b6f79a3` | Visor inicial y purga | Navegador, SBOM, revisión |
| #29 | `246ebbc` | Datos point-in-time y Alpaca SIP | Prueba con cuenta real, revisión |
| #31, sobre #5 | `3af9641` | Pronósticos futuros y snapshots causales | Datos reales, revisión |
| #33, sobre #28 | `3538c3e` | Visor: tres vistas activas y cinco pendientes | Datos reales, revisión |
| #30, sobre #28 | `ce3882a` | Qlib frente a scikit-learn | Revisión |

## Frentes activos

| Frente | Issues | Rama |
|---|---|---|
| Infraestructura y coordinación | #6, #9 | `claude/project-thread-7eopn5` |
| Validación científica | #13, #14, #16 | `claude/project-thread-u73y2b` (PR #31) |
| Datos Alpaca SIP | #10, #11, #12 | `claude/project-thread-x92efh` (PR #29) |
| Visor profesional | #20 | `claude/project-thread-l530g6` (PR #33) |
| Qlib, prueba aislada | #22, #24 | `claude/project-thread-i3ubm8` (PR #30) |
| Auditoría independiente | #8 | Hilo "Auditar los avances de Quant V2" |

Modelos comprobados el 27/12/2026: el alias `opus` ejecuta `claude-opus-5-6` y `haiku` ejecuta `claude-haiku-5-5`, según el identificador que informa cada agente. Las siete definiciones de `.claude/agents/` cargan en Claude Code. Se lanzaron dos: `quant-lector` informó Haiku 5.5 y `quant-auditor-calidad`, Opus 5.6. Las otras cinco usan el mismo alias `opus` y no se han lanzado.

## Bloqueantes

- Validación real de #4/#5 y acceso SIP: requieren las credenciales de Alpaca en el equipo de Romel. La nube no las tiene ni alcanza `data.alpaca.markets`.
- Auditoría independiente (#8): abierta, sin dictamen todavía.
- #16 tiene una base sintética en #31; su cierre espera a #11 y #13. El ML real espera datos aptos.

## Próximo paso

Ejecutar las validaciones reales en el equipo de Romel y atender el dictamen de #8. Nada se fusiona antes.
