# Orden de arranque — reutilización efectiva primero

Decisión del OWNER (26/12/2026): aprovechar prioritariamente el conocimiento y el desarrollo ya realizado en repositorios públicos para acelerar Quant. Claude es el ejecutor; Haiku para búsqueda/lectura no crítica y Opus para desarrollo, integración y auditoría, según disponibilidad efectiva. No se requiere rehacer la investigación general.

## 1. Recuperación y límites

Leer EVALUACION_TECNICA_OPEN_SOURCE_V2.md, REUTILIZACION_OPEN_SOURCE_V2.md y PR #28; comprobar refs actuales y recuperar los candidatos por SHA fijado. Mantener la licencia propia sin cambios, el repositorio público y cero nuevas suscripciones. No copiar datasets, credenciales, marcas, binarios o código sin permiso. Licencias MIT/Apache y avisos de cada componente y dependencia deben comprobarse. No ejecutar instaladores ni scripts desconocidos; usar entornos aislados sin secretos. No sustituir el núcleo científico ni duplicar plataformas.

## 2. Primera ola de trabajo paralelo

| Frente | Origen y componentes prioritarios | Acción ejecutable | Evidencia de salida |
|---|---|---|---|
| Visual #20 | OpenTerminalUI 6800518578528e28a1849773d079f7ae5406662a: chartEngine, dibujo, replay, sincronización, overlays y layouts | Continuar PR #28; ya contiene replay.ts y drawingEngine.ts MIT. Probar en navegador; adaptar componentes restantes que sean útiles, sin arrastrar backend o autenticación. | Visor sintético interactivo, pruebas de cambio de ticker, dibujo, replay, benchmark 1000/10000 barras, lock y avisos. |
| Datos #10–#12 | TalyxTerminal d24906dfe47a4798a931ce7824e06b8b2844c7d5: modules/market/backend/sources/alpaca.py, calendario, paginación, identidad, freeze_store.py | Aprovechar diseño y funciones aptas para mejorar cliente existente; verificar SIP local con credenciales autorizadas, sin publicar RAW; contrato de disponibilidad temporal y ajustes. | Fixtures de retraso/feriados/cierres tempranos/splits y evidencia sanitizada de acceso si disponible. |
| Ciencia #13/#16/#24 | Talyx signal_engine/generators.py y freeze_store.py; Quant #4/#5/#28 | Adaptar controles de madurez de etiquetas y congelación; #28 ya incluye purga experimental propia. Preservar validadores y revisar causalidad real. | Pruebas de fuga, manifiesto de datos, comparación con baseline y registro de límites. |
| ML/experimentos #22/#24 | Microsoft Qlib 8a165037314818e6d6b93dc165841e5582063a74: StaticDataLoader, DatasetH, LinearModel, RollingGen, MLflowRecorder | Preparar POC aislado con fixtures, contrastar scikit-learn/MLflow directo usando mismo dataset, folds y métricas. Adoptar Qlib solo si aporta ahorro neto y compatibilidad. | Paridad, reproducibilidad, dependencias y costo de adaptación; no bloquear I1 ni publicar predicciones reales. |
| Backend/integración #9/#20 | Quant y contratos revisados de Talyx | Una API/snapshot compartida; reutilizar adaptadores y esquemas aptos, no traer SDK completo. | Contrato versionado, fixtures, pruebas de paridad y candidata única tras revisión. |

Talyx drawings/registry.ts es candidato puntual para Fibonacci y geometría si falta en OpenTerminalUI. No usar dos motores gráficos. Los estudios de eventos, inferencia, casos similares y Centinela mantienen los requisitos propios de Quant; reutilizar bibliotecas verificadas cuando corresponda.

## 3. Método obligatorio por componente

Identificar ruta y SHA upstream ya evaluados → elegir reutilización literal, adaptación, dependencia o referencia conceptual → verificar licencia/avisos y compatibilidad → prueba aislada → integrar al candidato si pasa revisión → medir ahorro frente a implementación mínima. Solo desarrollar desde cero si no hay solución compatible, segura, científicamente válida o que reduzca esfuerzo. No detener toda la ola si un componente no pasa; documentar rechazo y continuar con otros.

Handoff breve en issue: componente, URL/SHA, licencia, archivos y dependencias, acción tomada, pruebas y resultado, esfuerzo de adaptación medido, bloqueantes y próximo paso. Registrar también resultados negativos. El coordinador conserva índice, evita duplicación y actualiza STATUS.md. La lectura de repositorios es selectiva y delegada a Haiku; decisiones críticas contrastadas por Opus.

## 4. Criterio de inicio y entrega

Iniciar ejecución real, no un segundo estudio general ni clonación indiscriminada. El primer informe debe contener tareas reservadas y evidencia de componentes probados o incorporados; distinguir preparación de resultados. No declarar agentes activos sin confirmación. Mantener #4/#5/#7/#28, controles independientes y GO de fusión. Qlib es opcional y su evaluación con fixtures no sustituye validación real. Primera entrega UAT sigue siendo U0/U1/U2 y ocho rutas con estados honestos. No garantizar porcentajes de ahorro sin medición.
