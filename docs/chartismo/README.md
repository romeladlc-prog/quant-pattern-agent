# Motor chartista: reutilización de código público

Auditoría pedida por el OWNER el 26/12/2026 (Lima). Base: `main` en `85cdeef`. **Es una propuesta: no hay integración, dependencias nuevas ni cambios en `src/`.** El autor es Claude; falta la revisión independiente (#8).

## Conclusión

Reutilizar conviene, pero ahorra menos de lo que el número de repositorios sugiere: **unas 38 de 243 horas (16 %)** en el escenario probable, con un rango de −9 a 85. Más de la mitad viene de una sola pieza, TA-Lib. El mayor recorte de horas no está en copiar más código, sino en **construir por etapas**: la primera cuesta unas 126 horas (101 a 151) y permite decidir con datos si las otras 79 valen la pena.

La razón para ir por etapas es la precisión. En series sintéticas, el mejor detector con licencia compatible acierta 14 de cada 100 figuras que señala, y en datos reales los dos detectores causales coinciden en un solo hombro-cabeza-hombro de 20 y 39. Encontrar figuras es fácil; descartar las que no lo son no lo resuelve ninguno de los 14 repositorios.

**Corrección del 27/12/2026.** La primera versión decía que las figuras reales no se distinguen del azar. La [revisión independiente](https://github.com/romeladlc-prog/quant-pattern-agent/issues/8#issuecomment-8109944615) mostró que la prueba usada, contar figuras en velas reales y desordenadas, no puede demostrarlo. Se retira esa conclusión: **no sabemos todavía si las figuras reales aportan información.**

## Respuestas a las nueve preguntas

1. **¿Cuánto podemos aprovechar?** De los detectores (136 h), cerca del 28 %. Del motor completo, el 16 %. Quant ya tiene los pivotes causales, los estados y las pruebas de causalidad que casi todos esos repositorios no tienen.
2. **¿Qué repositorios sirven?** TA-Lib, ChartPatternRecognitionLib y neurotrader888 (este no estaba en la lista). Harmonic-Trading-Lab y smart-money-concepts, solo si más adelante se piden armónicos o huecos FVG.
3. **¿Qué componentes?** Las 61 funciones de velas de TA-Lib; hombro-cabeza-hombro y ajuste de líneas de neurotrader888; reglas de validación y casos de prueba de ChartPatternRecognitionLib para dobles suelos, triángulos, cuñas y rectángulos.
4. **¿Cuántas horas ahorra cada uno?** Velas 20, hombro-cabeza-hombro 7, líneas 4, triángulos y afines 4, dobles 2, banderas 1. Ver [04](04_ESTIMACION_AHORRO.md).
5. **¿Qué combinación ahorra más?** Con licencias compatibles, esas tres. `stock-pattern` ahorraría unas 13 horas más, pero obligaría a publicar Quant bajo GPL-3.0. Ver [02](02_MATRIZ_COMPARATIVA.md).
6. **¿Qué desarrollamos nosotros?** El contrato de figura, el filtro que descarta figuras falsas, la calibración y validación con datos reales, y la conexión con el motor y el visor: 107 horas que nadie resuelve por nosotros.
7. **¿Cuál es la arquitectura?** Una sola capa geométrica propia sobre los pivotes de Quant, con TA-Lib como única dependencia nueva y opcional. Ver [03](03_PLAN_APROVECHAMIENTO.md).
8. **¿Cuánto tiempo total?** 205 horas equivalentes de un desarrollador sénior, entre 164 y 246 si todo cuesta un 20 % menos o más: 126 en la primera etapa y 79 en la segunda. Son equivalencias de esfuerzo, no fechas. Ver [05](05_PLAN_IMPLEMENTACION.md).
9. **¿Qué riesgos quedan?** La baja precisión (el principal), no saber si las figuras aportan información, la escasa coincidencia entre detectores, la licencia propia de Quant sin decidir y la falta de una verdad de referencia en datos reales. Ver [03](03_PLAN_APROVECHAMIENTO.md#riesgos).

## Decisiones del OWNER

1. Aprobar la primera etapa con esta estrategia, incluida TA-Lib como dependencia opcional.
2. Mantener la exclusión de código GPL. Va ligada a la licencia propia del repositorio, que sigue pendiente.

## Documentos

1. [Auditoría individual](01_AUDITORIA_REPOSITORIOS.md)
2. [Matriz comparativa y combinaciones](02_MATRIZ_COMPARATIVA.md)
3. [Plan de aprovechamiento](03_PLAN_APROVECHAMIENTO.md)
4. [Estimación de ahorro](04_ESTIMACION_AHORRO.md)
5. [Plan de implementación](05_PLAN_IMPLEMENTACION.md)

Código y resultados: [`poc/chart_patterns/`](../../poc/chart_patterns/README.md).
