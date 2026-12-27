# Línea base de Quant V2 (#9)

Medida el 27/12/2026 (UTC) en Linux x86_64, Python 3.12.3, 4 CPU y 15 GB de RAM, sin credenciales. Versiones exactas en [requirements-baseline-py312.txt](../requirements-baseline-py312.txt). Todo es sintético: no prueba nada sobre datos reales.

## Resultados por rama

Comandos: `python -m pytest -q` y `python validate_patterns.py --synthetic`.

| Rama | SHA | pytest | Sintética | Tiempo pytest / sintética |
|---|---|---|---|---|
| main | `eee8c43` | 92 aprobadas | 4/4 | 39 s / 128 s |
| PR #4 | `875b66b` | 108 aprobadas | 4/4 | 65 s / 115 s |
| PR #5 (sobre #4) | `5f89ac6` | 116 aprobadas | 4/4 | 75 s / 120 s |
| PR #28 | `b6f79a3` | 100 aprobadas y 5 subtests | 4/4 | 43 s / 160 s |
| #5 + #28 + #7 + #29, combinación de prueba | sin publicar | 168 aprobadas y 5 subtests | 4/4 | no comparable |
| La anterior + #31 (`3af9641`) | sin publicar | 206 aprobadas y 5 subtests | no repetida | no comparable |
| La anterior + #33 (`3538c3e`), con #29 en `246ebbc` | sin publicar | 235 aprobadas y 5 subtests | 4/4 | no comparable |
| **Todas las ramas en los SHA auditados** | sin publicar | 257 aprobadas y 5 subtests | 4/4 | no comparable |

- La última fila combina #5 `5f89ac6` (incluye #4), #29 `6173d53`, #31 `c1a13cb`, #28 `b6f79a3`, #33 `f507a34`, #30 `7879e8d` y #32 `45e821e` (incluye #7). Es la suite de `tests/`; no incluye las pruebas de interfaz de #33 ni las de `poc/ml_qlib`. Los únicos conflictos fueron los ya documentados entre #4 y #29.
- La sintética usa 4 activos de 600 barras diarias. Los tiempos son de una sola ejecución en una máquina compartida, así que solo orientan.
- El issue #6 cita 88 pruebas para main. Eran las de la Fase 7; la Fase 6.1 (PR #3) se fusionó después y hoy son 92.
- La combinación suma exactamente las pruebas de cada rama: 116 + 8 + 44 = 168. #31 añade 46, de las que 8 ya estaban en #28: 206. #31 no cambia `src/patterns`, así que la sintética no se repitió.

## Candidata integrada

PR #34, rama `candidata/quant-v2-i1`. Reúne los nueve PR en estos SHA, sin fusionar nada en main: #4 `875b66b`, #5 `5f89ac6`, #7 `3b3d2eb`, #28 `b6f79a3`, #29 `a97c16c`, #30 `7879e8d`, #31 `536bdd5`, #32 y #33 `ab714cf`. Conserva los commits originales de cada rama.

| Prueba | Resultado |
|---|---|
| `tests/` completa, con las del visor | 270 aprobadas y 5 subtests |
| `validate_patterns.py --synthetic` | 4/4 |
| `validate_regime_reproducibility.py --synthetic`, ARM, 2 repeticiones | correcta |
| Interfaz: vitest, tipos, compilación, licencias y copias de terceros | 125 aprobadas; lo demás, correcto |
| Navegador, Chromium con la API local | 12 de 12 |
| `poc/ml_qlib`, sin Qlib y con Qlib | 19 y 43 aprobadas (las 43 incluyen las 19) |
| `tools/check_reuse.py` | 42 de 42 copias presentes y sin cambios |

Todo con datos sintéticos, en Linux y Python 3.12.3. Falta repetirlo en Windows. Las pruebas de regímenes, navegador y `poc/ml_qlib` se ejecutaron en local con #31 en `1c56ddb`; las demás, en el SHA indicado. La auditoría aún no ha revisado `536bdd5`.

Cambios propios de la candidata: la resolución de los conflictos, `tests/test_context_availability_integration.py` y el índice de copias sin las entradas que #33 sustituye.

## Orden de fusión recomendado

**Opción recomendada:** fusionar la candidata de una vez, con un commit de fusión y sin *squash*. Es la única combinación probada entera y evita repetir a mano los conflictos.

**Si se prefiere PR por PR:**
1. #7 y luego #32: solo documentación, configuración y CI.
2. #4, #5 y #31, en ese orden. #5 no debe quedar sin #31, que lleva sus correcciones.
3. #29, resolviendo el conflicto descrito abajo.
4. #28, #33 y #30.

En ambos casos, después se repite la suite sobre main. Cada fusión necesita la aceptación de Romel.

**Conflicto conocido entre #4 y #29**, en `src/patterns/evidence.py` y `CHANGELOG.md`. En `evidence.py` hay que conservar las dos partes: el `return` de #29, que elimina `_available`, y la función `attach_empty_timeframe` de #4. Las dos funciones crean las mismas columnas, con y sin `available_at`.

**Fallo encontrado al combinar #29 y #33, ya corregido.** La unión entre timeframes fallaba si las fechas venían en resoluciones distintas (nanosegundos y microsegundos), algo que pandas 3 permite. Ninguna de las dos ramas lo mostraba por separado. #29 lo corrige en `246ebbc` con una prueba. La sintética 4/4 de la última fila se midió con esa misma corrección en `evidence.py`, antes de fusionar los últimos commits de #29 y #33.

La candidata añade la prueba que ninguna rama podía tener por separado: un timeframe de contexto vacío (#4) con barras que traen `available_at` (#29). Falla si se vuelve a unir por hora de cierre.

## Componentes y pruebas

Referencia: main `eee8c43`, por importaciones directas en `tests/`.

| Componente | Pruebas |
|---|---|
| `src/data` | `test_feed_config`, `test_weekly`, `test_security` |
| `src/structure` | `test_structure`, `test_levels_asof`, `test_relative_strength`, `test_snapshot_recency` |
| `src/patterns` | `test_patterns`, `test_pattern_causality`, `test_pattern_state_machine` |
| `src/models` | `test_model_status` |
| `src/security.py`, `src/context/liquidity.py` | `test_security` |

Sin prueba que los importe directamente: `context/breadth.py`, `context/market_context.py`, `context/sentiment.py`, `features/statistical_features.py`, `models/complexity_models.py`, `patterns/common.py` y `validation/walk_forward.py`. Puede haber cobertura indirecta; no se midió.

## Pendiente de #9

- Repetir la combinación tras cualquier cambio en estas ramas. Las cifras corresponden solo a los SHA indicados.
- Benchmark de CPU, memoria y disco con 5 activos reales en el equipo de Romel, y después con 30 a 50. C8, que lo frenaba, ya está cerrado en #29.
