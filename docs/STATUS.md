# Estado — Quant V2

Corte: 27/12/2026 UTC (26/12 en Lima). Lo edita solo el coordinador. GitHub prevalece si hay diferencias.

- OWNER: Romel. Ejecutor: Claude (issue #6, comentario 8106969953). Repositorio público, cero nuevas suscripciones, sin órdenes reales.
- Primera prioridad: reutilizar antes de desarrollar ([ARRANQUE_REUTILIZACION.md](ARRANQUE_REUTILIZACION.md)). Registro en [INDICE_REUTILIZACION.md](INDICE_REUTILIZACION.md).
- Línea base, orden de integración y conflicto conocido: [LINEA_BASE_V2.md](LINEA_BASE_V2.md).

## Desarrollo en pausa

**Romel ordenó detener todo el desarrollo el 26/12/2026 a las 22:07 (Lima).** No se reanuda ni se fusiona nada sin una orden suya.

**main: `5969a36`.** Contiene las fusiones que Romel aprobó: la candidata #34 (`85cdeef`) y #29 (`f904840`). Integra #4, #5, #7, #28, #29, #30, #32 y #33 completos, y #31 hasta `536bdd5`. CI en verde.

## Trabajo abierto, sin fusionar

| PR y rama | SHA | Contenido | Revisión independiente |
|---|---|---|---|
| #31, `claude/project-thread-u73y2b` | `f4fc9e3` | Pronósticos AC-06/2: protocolo y resultado | Conforme en `d26d78e`; después se añadieron agregados, un diseño y scripts sin revisar |
| #35, `claude/project-thread-7eopn5` | Cabeza de la rama | Este estado, la línea base y el índice | Sin revisar |
| #36, `claude/project-thread-l530g6` | `ba7eb84` | Visor con datos SIP e IEX reales; corrige E2 | Conforme |
| #37, `claude/project-thread-bdnyzm` | `a4639fb` | Propuesta para el motor chartista, en borrador | Conforme en `29d9b62`; después solo se añadió el traspaso |
| #38, `claude/project-thread-x92efh` | `773eae5` | Dividendos, cambios de ticker y derechos de Alpaca | Conforme |
| Sin PR, `claude/project-thread-f375jz` | `e6a7b8f` | Guiones de la auditoría #8 | No aplica |

Las cinco ramas con PR se combinan con main sin conflictos de texto. **No se han probado juntas:** hay que hacerlo antes de fusionar más de una.

## Decisiones pendientes de Romel

1. Fusionar o no #31, #35, #36, #37 y #38, cada uno por separado.
2. Tipo de cuenta de Alpaca: real, solo simulación o solo datos. De eso depende qué contrato rige (#10). Mientras tanto, por precaución, los agentes usan solo agregados y no ajustan modelos nuevos con esos datos.
3. Alcance del motor chartista: etapa 1 (126 h, recomendada), dos etapas (205 h) o solo velas (12 h).
4. Reglas de AC-06/2, y que HMM2 y Markov2 dejen de figurar como estables.
5. Barras cortas: hoy en 4H solo se analiza la de 9:30 a 13:30, y en 1H falta la última media hora (#11).
6. Licencia propia del repositorio (#8).

## Solo en DESKTOP-EC1302N

No está en GitHub porque contiene precios de Alpaca, claves o entornos. No borrar sin revisarlo.

- `C:\dev\quant\quant-pattern-agent\.env`: claves. Los worktrees lo enlazan.
- `C:\dev\quant\worktrees\datos` (`ec348c3`, sin cambios locales): `data_store/`, 36 respuestas RAW de SPY, NVDA y AVGO, y `data_access_results/`, dos informes agregados. Las respuestas se pueden volver a descargar, pero no con las mismas fechas.
- `C:\dev\quant\data`: barras de Alpaca de los estudios de ciencia. La exportación `ac06_2_sip` está incompleta; la buena es `ac06_2_sip_v2`.
- `C:\dev\quant\results`: pronósticos por fecha de AC-06/2, episodios de patrones y regímenes. `patterns_sip_macro` no es válida; la correcta es `patterns_sip_macro_fred`.
- `C:\dev\quant\logs`.

**Conviene que Romel haga una copia privada de `data`, `results` y `data_store`:** hoy existen en un solo equipo.

Se pueden recrear: `chart-poc`, `worktrees\visor`, `venv-datos`, `venv-visor` y `venv312`.

## Cómo reanudar

1. Leer este archivo y el traspaso del frente: [ciencia (#14)](https://github.com/romeladlc-prog/quant-pattern-agent/issues/14#issuecomment-8110650599), [datos (#12)](https://github.com/romeladlc-prog/quant-pattern-agent/issues/12#issuecomment-8110501079), [visor (#20)](https://github.com/romeladlc-prog/quant-pattern-agent/issues/20#issuecomment-8110493822), [motor chartista](https://github.com/romeladlc-prog/quant-pattern-agent/blob/a4639fb7173b250519a8771bdb60f9e9674f48d3/docs/chartismo/HANDOFF.md) y [auditoría (#8)](https://github.com/romeladlc-prog/quant-pattern-agent/issues/8#issuecomment-8110503256).
2. Pedir a Romel las decisiones de arriba. Revisar #35 y los dos últimos commits de #31.
3. Combinar los PR aprobados en una copia de main y ejecutar todas las pruebas. Volver a mirar la auditoría y el SHA justo antes de fusionar.
4. Actualizar los worktrees del equipo a main.
5. Seguir con el benchmark de 5 activos reales y la prueba en Windows (#9).

## Situación conocida

- E2, visor en main: rechaza series con `capital_gains_distribution`. Falla de forma segura; lo corrige #36.
- La prueba de navegador del replay puede fallar a veces en main y en #38, por la posición del ratón. No muestra datos futuros; lo corrige #36.
- Ningún modelo está validado para pronosticar. En AC-06/2 ninguno supera a EWMA en volatilidad ni a cero en retorno. No repetir ese estudio ni abrir las etiquetas selladas posteriores al 18/09/2026.
- Regímenes: reproducibles con datos reales, pero la etiqueta puede cambiar de significado al reajustar (#13). HMM2 y Markov2 quedan solo como descripción.
- No se sabe si las figuras chartistas aportan información (#17).
- Las ejecuciones reales se hacen en el equipo de Romel; la nube no tiene credenciales.
- Qlib: evaluado, no adoptar (#22, #24).
- Decidido por Romel: SIP es la fuente predeterminada de los datos históricos.

Modelos comprobados el 27/12/2026: el alias `opus` ejecuta `claude-opus-5-6` y `haiku` ejecuta `claude-haiku-5-5`, según el identificador que informa cada agente. Las siete definiciones de `.claude/agents/` cargan en Claude Code. Se lanzaron dos: `quant-lector` informó Haiku 5.5 y `quant-auditor-calidad`, Opus 5.6. Las otras cinco usan el mismo alias `opus` y no se han lanzado.
