# Estado — Quant V2

Corte: 27/12/2026 UTC (26/12 en Lima). Lo edita solo el coordinador. GitHub prevalece si hay diferencias.

- OWNER: Romel. Ejecutor: Claude (issue #6, comentario 8106969953). Repositorio público, cero nuevas suscripciones, sin órdenes reales.
- Primera prioridad: reutilizar antes de desarrollar ([ARRANQUE_REUTILIZACION.md](ARRANQUE_REUTILIZACION.md)). Registro en [INDICE_REUTILIZACION.md](INDICE_REUTILIZACION.md).
- Línea base, orden de integración y conflicto conocido: [LINEA_BASE_V2.md](LINEA_BASE_V2.md).

## Ramas y PR

**main: `5969a36`.** Romel aprobó el 27/12/2026 (UTC) fusionar la candidata #34 (`85cdeef`) y después #29 en `f904840`. Integra #4, #5, #7, #28, #29, #30, #32 y #33 completos, y #31 hasta `536bdd5`. El trabajo nuevo parte de main.

| PR abierto | Contenido | Le falta |
|---|---|---|
| #31 | Protocolo de pronósticos AC-06/2 | Aprobación de Romel. Conforme en `56ada98`; lo posterior está por revisar |
| #36 | Visor con datos SIP e IEX reales; corrige E2 | Aprobación de Romel. Conforme en `ba7eb84` |
| #37 | Propuesta de reutilización para el motor chartista (`be1ec5d`) | Auditoría y decisión de Romel |

## Frentes activos

| Frente | Issues | Rama |
|---|---|---|
| Infraestructura y coordinación | #6, #9 | `claude/project-thread-7eopn5` |
| Validación científica | #13, #14, #16 | `claude/project-thread-u73y2b` (PR #31) |
| Datos Alpaca SIP | #10, #11, #12 | Fusionado (#29) |
| Visor profesional | #20 | `claude/project-thread-l530g6` (PR #36) |
| Qlib, prueba aislada | #22, #24 | Terminado: no adoptar |
| Motor chartista, propuesta | #6 | PR #37 |
| Auditoría independiente | #8 | Hilo "Auditar los avances de Quant V2", dictamen publicado |

Modelos comprobados el 27/12/2026: el alias `opus` ejecuta `claude-opus-5-6` y `haiku` ejecuta `claude-haiku-5-5`, según el identificador que informa cada agente. Las siete definiciones de `.claude/agents/` cargan en Claude Code. Se lanzaron dos: `quant-lector` informó Haiku 5.5 y `quant-auditor-calidad`, Opus 5.6. Las otras cinco usan el mismo alias `opus` y no se han lanzado.

## Bloqueantes

- E2, visor en main: rechaza series con `capital_gains_distribution`. Falla de forma segura; lo corrige #36.
- [Auditoría independiente](https://github.com/romeladlc-prog/quant-pattern-agent/issues/8#issuecomment-8109863627): E1 cerrado con #29. E2 corregido en #36, sin fusionar.
- Cada fusión nueva necesita la aprobación de Romel; las del 27/12 cubrían solo #34 y #29.
- Regímenes: reproducibles con datos reales, pero la etiqueta puede cambiar de significado al reajustar (#13). HMM2 y Markov2 quedan solo como descripción.
- Un `ALPACA_DATA_FEED=iex` guardado en `.env` prevalece sobre SIP. Conviene revisarlo en el equipo de Romel.
- Macro con datos reales: validación en curso en el equipo de Romel (#13).
- Las ejecuciones reales se hacen en el equipo de Romel; la nube no tiene credenciales.
- #16 tiene una base sintética en #31; su cierre espera a #11 y #13. El ML real espera datos aptos.

## Próximo paso

1. Validación macro con datos reales y estudio de pronósticos (#13, #14).
2. Conectar el visor a datos reales (#20).
3. Benchmark de 5 activos reales y prueba en Windows (#9).

Decidido por Romel: SIP es la fuente predeterminada de los datos históricos. Pendiente de Romel: fusiones de la tabla, propuesta chartista (#37) y licencia propia del repositorio (#8).
