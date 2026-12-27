# 5. Plan de implementación

No empieza hasta que el OWNER apruebe las decisiones del [resumen](README.md#decisiones-del-owner). Cada entrega es un PR propio y cada fusión se aprueba aparte.

## Etapa 1: 126 horas

| Orden | Entrega | Horas | Depende de | Responsable | Criterio de aceptación |
|---|---|---|---|---|---|
| 1 | Contrato de figura y banco de pruebas en `tests/` | 16 | Aprobación | Patrones | Suite actual intacta. Umbrales y criterios congelados por escrito antes de medir |
| 2 | Velas con TA-Lib opcional | 12 | 1 | Patrones | 0 cambios al añadir barras. Quant funciona sin TA-Lib. Aviso BSD y versión fijada |
| 3 | Hombro-cabeza-hombro, dobles, rectángulo y líneas | 43 | 1 | Patrones | 0 cambios al añadir barras, invariancia a la escala, recall ≥ 0,70 por figura en series sintéticas nuevas |
| 4 | Filtro de azar y validación real | 25 | 3 | Ciencia | Ver la puerta de decisión |
| 5 | Motor, API y visor | 22 | 1 para el contrato; 3 para datos | Backend y visor | Las siete familias dan el mismo resultado que antes. La figura aparece solo desde `available_at` |
| 6 | Documentación y revisión independiente | 8 | 2 a 5 | Auditoría #8 | Dictamen sobre el SHA exacto, por alguien distinto del autor |

La entrega 2 y el inicio de la 5 pueden ir en paralelo con la 3.

## Puerta de decisión

Umbrales propuestos; se congelan en la entrega 1, antes de ver resultados:

- Como máximo 5 figuras falsas por cada 1.000 barras de azar (hoy el prototipo da 40).
- En datos reales, frecuencia mayor que en velas desordenadas, con un intervalo del 95 % que excluya la igualdad. Se mide por figura y con activos o fechas no usados aquí.
- Precisión de al menos 0,60 frente a un etiquetado ciego de unas 200 ventanas. Hacen falta dos personas que etiqueten, unas 2 o 3 horas cada una.

La figura que no cumpla se queda como dibujo experimental o se retira. Si no cumple ninguna, no se hace la etapa 2. Pasar la puerta demuestra que se detecta bien la figura, **no que prediga precios**: eso corresponde a #17 y #18.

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
