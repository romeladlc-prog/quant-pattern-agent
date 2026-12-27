# 5. Plan de implementación

No empieza hasta que el OWNER apruebe las decisiones del [resumen](README.md#decisiones-del-owner). Cada entrega es un PR propio y cada fusión se aprueba aparte.

## Etapa 1: 126 horas

| Orden | Entrega | Horas | Depende de | Responsable | Criterio de aceptación |
|---|---|---|---|---|---|
| 1 | Contrato de figura y banco de pruebas en `tests/` | 16 | Aprobación | Patrones | Suite actual intacta. Umbrales y criterios congelados por escrito antes de medir |
| 2 | Velas con TA-Lib opcional | 12 | 1 | Patrones | 0 cambios al añadir barras. Quant funciona sin TA-Lib. Aviso BSD y versión fijada |
| 3 | Hombro-cabeza-hombro, dobles, rectángulo y líneas | 43 | 1 | Patrones | 0 cambios al añadir barras, invariancia a la escala, recall ≥ 0,70 por figura en series sintéticas nuevas |
| 4 | Filtro de figuras falsas y validación real | 25 | 3 | Ciencia | Ver la puerta de decisión |
| 5 | Motor, API y visor | 22 | 1 para el contrato; 3 para datos | Backend y visor | Las siete familias dan el mismo resultado que antes. La figura aparece solo desde `available_at` |
| 6 | Documentación y revisión independiente | 8 | 2 a 5 | Auditoría #8 | Dictamen sobre el SHA exacto, por alguien distinto del autor |

La entrega 2 y el inicio de la 5 pueden ir en paralelo con la 3.

## Puerta de decisión

Umbrales propuestos; se congelan en la entrega 1, antes de ver resultados. Se aplican a las cinco figuras de la etapa 1: hombro-cabeza-hombro, su inverso, doble techo, doble suelo y rectángulo.

1. **Falsas alarmas:** como máximo 5 por cada 1.000 barras de paseo aleatorio, **sumando las cinco figuras** (hoy el prototipo da 40 con doce).
2. **Recall sintético:** al menos 0,70 por figura, con series nuevas.
3. **Precisión real:** etiquetado ciego de 250 ventanas de activos o fechas no usados aquí: 40 detecciones de cada figura y 50 ventanas sin detección mezcladas. Dos personas etiquetan por separado, unas 3 horas cada una, y se informa su acuerdo. La figura pasa si el límite inferior de su intervalo, corregido por las cinco comparaciones (Holm), supera 0,50. Con 40 ventanas eso exige acertar cerca de tres de cada cuatro.

Cada figura pasa o no por separado; la que no pasa queda como dibujo experimental o se retira. **La etapa 2 se propone solo si pasan al menos tres de las cinco.**

La frecuencia frente a velas desordenadas se informa, pero no decide: un control mostró que puede rechazar un detector que funciona. Pasar la puerta demuestra que se detecta bien la figura, **no que prediga precios**: eso corresponde a #17 y #18.

## Etapa 2: 79 horas, solo si se pasa la puerta

| Orden | Entrega | Horas | Criterio |
|---|---|---|---|
| 7 | Triángulos y cuñas | 24 | Los mismos de la entrega 3 y de la puerta |
| 8 | Banderas y banderines | 19 | Igual. Son las de peor resultado al reutilizar |
| 9 | Filtro ampliado y calibración | 20 | Puerta con las figuras nuevas |
| 10 | Conexión, documentación y revisión | 16 | Dictamen independiente |

Armónicos, tazas y FVG quedan fuera hasta que se pidan.

## Pruebas obligatorias en cada entrega

1. Repetición barra a barra: ninguna figura cambia ni desaparece por añadir barras.
2. Misma respuesta al multiplicar los precios por una constante.
3. Figuras sintéticas con semilla nueva, casi-figuras y paseos aleatorios.
4. Suite completa de Quant, sin modificar ninguna prueba.
5. Licencia, SHA y archivo de origen registrados para todo lo portado.

## Tiempo

205 horas equivalentes no son 205 horas de calendario. El código lo escribe Claude y va mucho más rápido: esta auditoría, con unas 1.300 líneas de prueba de concepto, se hizo en menos de una hora. Lo que marcará las fechas es la revisión independiente, el etiquetado y las aprobaciones, que no puedo estimar.

## Relación con otros trabajos

| Trabajo | Relación |
|---|---|
| #13 y AC-06/2 | Sin dependencia; no se tocan sus datos ni su ejecución |
| #15 | El puntaje de figuras espera a sus reglas de comparabilidad |
| #17 y #18 | Miden si las figuras sirven, con datos no usados aquí |
| #20 y PR #36 | El visor recibe las figuras por el canal nuevo |
| #23 | El escáner puede usar las figuras cuando pasen la puerta |
