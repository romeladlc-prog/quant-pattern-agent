# Traspaso: auditoría chartista en pausa

Romel detuvo todo el desarrollo el 26/12/2026 (Lima). Este trabajo queda guardado en el PR #37 (borrador), rama `claude/project-thread-bdnyzm`, base `85cdeef`. No se fusionó nada.

## Estado
- **Terminado:** los cinco documentos, la prueba de concepto y los resultados agregados.
- **Revisión independiente:** conforme como propuesta en `29d9b62` (issue #8). CI en verde en ese SHA. Después solo se añadió este archivo.
- **No iniciado:** ninguna entrega del [plan](05_PLAN_IMPLEMENTACION.md). `src/`, `tests/`, CI y dependencias no cambian.

## Decisiones pendientes de Romel
1. Alcance: solo la etapa 1 (126 h, recomendada), las dos etapas (205 h) o solo velas con TA-Lib (12 h).
2. Mantener fuera el código GPL; depende de la licencia propia del repositorio.
3. Qué tipo de cuenta de Alpaca tiene. Hasta saberlo, trabajar con datos sintéticos o agregados: puede afectar al etiquetado de gráficos.

## Al retomar
1. Leer el [resumen](README.md) y confirmar la decisión de alcance.
2. Empezar por la entrega 1 y congelar en ella los umbrales de la puerta. Fijar si el intervalo es de una o dos colas (de 26 a 29 aciertos de 40).
3. Tener en cuenta que la puerta es exigente: según la revisión, una figura con precisión real de 0,60 pasaría entre el 7 % y el 32 % de las veces.
4. El «14 de cada 100» del resumen es un promedio global; por figura llega a 0,56 en hombro-cabeza-hombro.

## Qué no está en GitHub, a propósito
- Repositorios externos: se recuperan con `poc/chart_patterns/fetch_repos.py` en su SHA.
- Precios de Alpaca: no se suben. En `DESKTOP-EC1302N` queda `C:\dev\quant\chart-poc` con el entorno y los mismos resultados agregados; se puede borrar.
