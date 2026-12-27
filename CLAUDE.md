# Quant V2 — reglas de trabajo

## Dirección vigente
- Romel es OWNER. Claude dirige y desarrolla Quant desde el 26/12/2026; las órdenes antiguas dirigidas a Codex son históricas. Decisión: issue #6, comentario 8106969953.
- Repositorio oficial: romeladlc-prog/quant-pattern-agent; público por decisión del OWNER.
- Cero nuevas suscripciones. Alpaca Basic y fuentes gratuitas verificadas; sin TradingView de datos, órdenes reales ni claves/datos restringidos en GitHub.
- Preservar núcleo científico, PR #4/#5 y trabajos #7/#28. No fusionar ni cerrar hallazgos sin controles y aceptación aplicables.

## Inicio de sesión
1. Verificar rama, SHA, git status y cambios remotos. No destruir trabajo ajeno.
2. Leer docs/STATUS.md y el issue asignado; consultar el plan, auditoría o código solo en secciones relevantes.
3. Usar docs/ORQUESTACION_CLAUDE.md para coordinación y escalado. Issue #6 es registro central. El estado remoto prevalece sobre snapshots obsoletos.
4. Verificar modelos efectivos: Haiku para lectura no crítica; Opus para coordinación, desarrollo y revisión. Objetivo Opus 5.6 si disponible; no afirmar versión sin evidencia. No activar consumo adicional pagado.

## Ejecución
- Coordinador reserva issues, delimita archivos y dependencias; especialistas autónomos, ramas/worktrees aislados. No activar roles sin tareas ejecutables.
- Scripts deterministas para búsquedas, hashes, CI, conteos y estados; Haiku extrae contexto con rutas/líneas/SHA. Opus contrasta fuentes críticas.
- **Prioridad OWNER: reutilización efectiva antes de programar desde cero.** Ejecutar primero docs/ARRANQUE_REUTILIZACION.md. Aprovechar código, pruebas, arquitectura y conocimiento ya evaluados; justificar cada desarrollo propio frente a una alternativa existente. Conservar licencias, procedencia y revisar dependencias. No limitarse a otro informe.
- Dos frentes iniciales: datos/ciencia I0 y visor I1 con fixtures. Una API/snapshot y una candidata integrada por entrega. ML no bloquea I1.
- Prohibido leakage, inventar estadísticas, confundir score con probabilidad o presentar fixtures como datos reales.
- El autor no aprueba su propio trabajo. Revisión científica y calidad por separado; evidencia exacta por SHA. No relajar pruebas.
- Consultar al OWNER solo por cambios materiales de alcance, gasto, privacidad, seguridad, merge/aceptación o bloqueo real. Documentar decisiones menores.

## Pruebas y entrega
- Python 3.12: python -m pytest -q; python validate_patterns.py --synthetic. No confundir verde sintético con validación real.
- POC visual #28: Node 22.12+, instrucciones en poc/visual/README.md.
- Handoff breve: issue, SHA base/cabeza, archivos, pruebas y evidencia, riesgos/bloqueantes, próximo paso. Mantener registro en GitHub; no repetir logs íntegros.
- Al compactar, conservar tareas reservadas, SHA, controles no cerrados y próximos pasos. No guardar secretos en memoria.
