# 4. Estimación de ahorro

**Unidad:** hora equivalente de un desarrollador sénior, con sus propias pruebas. **Es juicio técnico**, apoyado en el tamaño del código leído, los fallos encontrados y lo que costó adaptar cada pieza en la prueba de concepto. No es una medición de productividad. La aritmética se reproduce con [`estimate.py`](../../poc/chart_patterns/estimate.py).

## Por componente, escenario probable

| Componente | Desde cero | Auditar | Adaptar | Integrar | Pruebas y correcciones | Mantener (1.er año) | Total reutilizando | **Ahorro neto** |
|---|---|---|---|---|---|---|---|---|
| Velas, TA-Lib | 32 | 2 | 1 | 4 | 3 | 2 | 12 | **20** |
| Hombro-cabeza-hombro, neurotrader888 | 22 | 1 | 5 | 3 | 5 | 1 | 15 | **7** |
| Líneas, neurotrader888 | 14 | 1 | 2 | 2 | 4 | 1 | 10 | **4** |
| Triángulos, cuñas y rectángulos, reglas de ChartPatternRecognitionLib | 34 | 3 | 14 | 4 | 8 | 1 | 30 | **4** |
| Dobles, reglas de ChartPatternRecognitionLib | 14 | 1 | 5 | 2 | 4 | 0 | 12 | **2** |
| Banderas, idea de neurotrader888 | 20 | 1 | 8 | 3 | 6 | 1 | 19 | **1** |
| **Suma** | **136** | 9 | 35 | 18 | 30 | 6 | **98** | **38** |

Las 32 horas de velas suponen programar unas 20 figuras útiles, no las 61. Contar las 61 inflaría el ahorro.

Opcionales, fuera del total: armónicos 26 → 19 (ahorro 7), tazas y bases 24 → 21 (ahorro 3), FVG y bloques 14 → 12 (ahorro 2).

## Componentes descartados

| Componente | Desde cero | Auditar | Adaptar | Integrar | Pruebas | Mantener | Total | Ahorro |
|---|---|---|---|---|---|---|---|---|
| Líneas de pytrendline | 14 | 2 | 8 | 4 | 6 | 4 | 24 | −10 |
| Figuras de price-action-lib | 90 | 3 | 45 | 6 | 26 | 6 | 86 | 4 |
| ChartPatternRecognitionLib enlazado en C++ | 0* | 2 | 6 | 12 | 8 | 6 | 34 | −34 |
| stock-pattern (GPL-3.0) | 90 | 3 | 30 | 5 | 22 | 3 | 63 | 27 |

Los demás no tienen código aprovechable por licencia o por método, así que su ahorro es cero.

\* En la combinación C sus figuras ya las cubre price-action-lib, así que enlazarlo no evita trabajo. Los 4 de price-action-lib no compensan: no tiene pruebas y falla en causalidad.

## Trabajo propio que nadie evita

| Pieza | Horas |
|---|---|
| Filtro, calibración y validación con datos reales | 45 |
| Motor, evidencias y API | 20 |
| Documentación y apoyo a la revisión independiente | 16 |
| Contrato de figura y estados, sobre los que ya existen | 10 |
| Capa del visor, sobre los dibujos que ya existen | 10 |
| Banco de pruebas: llevar la prueba de concepto a `tests/` | 6 |
| **Suma** | **107** |

## Escenarios

Son dos preguntas distintas y se muestran por separado.

**Cuánto se ahorra al reutilizar.** Lo desfavorable es que programar resulte barato y reutilizar, caro.

| | Conservador | **Probable** | Optimista |
|---|---|---|---|
| Programar desde cero | −20 % | tablas | +20 % |
| Reutilizar | +20 % | tablas | −20 % |
| Ahorro, abandonando a tiempo lo que no compensa | 4 h | **38 h** | 85 h |
| Ahorro, sin abandonar nada | −9 h | **38 h** | 85 h |

En el escenario conservador solo compensa TA-Lib: **es el único ahorro que resiste los tres**.

**Cuánto cuesta el motor con la combinación recomendada.** Lo desfavorable es que todo cueste más.

| | Favorable (−20 %) | **Probable** | Desfavorable (+20 %) | Desfavorable y el filtro cuesta el doble |
|---|---|---|---|---|
| Etapa 1 | 101 h | **126 h** | 151 h | 181 h |
| Etapa 2 | 63 h | **79 h** | 95 h | 119 h |
| Total | 164 h | **205 h** | 246 h | 300 h |

El ±20 % es un supuesto, no un intervalo estadístico.

## Lo que ahorra más que copiar código

- **Etapas.** La primera cuesta 126 h. Si las figuras no pasan la puerta, se evitan las otras 79 h.
- **Lo que Quant ya tiene.** Repetir estados, dibujos del visor y banco de pruebas costaría unas 58 horas más. No se cuentan como ahorro de esta auditoría.
- **Descartes.** La combinación C costaría unas 58 horas más que la recomendada.

La parte que menos se conoce es el filtro (45 h): ningún repositorio lo resuelve y podría desviarse más del 20 %; por eso la última columna.
