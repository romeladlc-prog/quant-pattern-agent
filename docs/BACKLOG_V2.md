# Quant V2.0 — Backlog ejecutable y dependencias

> **Decisión vigente del OWNER — 26/12/2026:** Claude sustituye a Codex como responsable de desarrollo y coordinación técnica de Quant. Véase [registro de decisión](https://github.com/romeladlc-prog/quant-pattern-agent/issues/6#issuecomment-8106969953). Las menciones históricas a Codex en este documento corresponden al plan anterior y no constituyen instrucciones vigentes. Se conserva el GO incremental, repositorio público, alcance, controles y avances existentes. Política propuesta de modelos: Haiku para lectura no crítica; Opus 5.6 para coordinación, desarrollo y revisión compleja, sujeto a disponibilidad y verificación efectiva en Claude Code. Sin nuevas suscripciones.

Registro: 24/12/2026 (Lima). Padre: [#6](https://github.com/romeladlc-prog/quant-pattern-agent/issues/6). Plan y auditoría: [PR #7](https://github.com/romeladlc-prog/quant-pattern-agent/pull/7), [plan maestro](PLAN_MAESTRO_V2.md), [auditoría](AUDITORIA_CIENTIFICA_V2.md). El OWNER autorizó continuar con la descomposición; posteriormente confirmó Codex como desarrollador (no Claude) y mantener Quant público por el momento. Véase [evaluación de reutilización de código público](REUTILIZACION_OPEN_SOURCE_V2.md). **Planificación, no GO de implementación ni cierre de hallazgos.** Los equipos son roles propuestos, no agentes ya desplegados o asignados. Las dependencias siguientes son de aceptación, salvo cuando se indique expresamente inicio; se permite diseño con fixtures en paralelo después del GO correspondiente.

## 1. Matriz de 20 issues

| Issue | ID | Trabajo | Equipo líder propuesto | Dependencias de aceptación |
|---|---|---|---|---|
| #8 | AC-13 | Gobernanza, licencias, privacidad y revisión independiente G0 | OWNER + Seguridad | Ninguna |
| #9 | AC-10 | Baseline, integración, benchmark y coordinación | Director científico + Integración | Coordinar #8 |
| #10 | AC-09 | Alpaca Basic, SIP, cobertura y permisos | Datos | #8 (derechos), #9 |
| #11 | AC-02 | Contrato temporal, calendario, completitud | Datos + Backend | #9, #10 |
| #12 | AC-03 | Ajustes corporativos, identidad y universo | Datos + Quant | #10, #11 |
| #13 | AC-01 | Validación real F7.1/F4.1-R y PR #4/#5 | Econometría + Integración | #9–#12; #4 precede #5 |
| #14 | AC-06 | Volatilidad, retornos y referencias | Econometría + Estadística | #11–#13 |
| #15 | AC-07 | Score y cobertura | Patrones + UX | #11, #13 |
| #16 | AC-04 | Snapshots, etiquetas maduras y splits | Ciencia de datos + Backend | #9, #11–#13 |
| #17 | AC-05 | F8-A eventos y casos comparables | Estadística | #12, #13, #16 |
| #18 | AC-08 | F8-B backtesting y registro experimental | Quant + Estadística | #16, #17 |
| #19 | AC-11 | Regímenes, macro, intermercado y fundamentales | Econometría + Datos | #10–#14; #16–#18 para uso predictivo |
| #20 | AC-12 | Visor profesional y ocho páginas U0–U7 | UX + Frontend + API | #9 para contratos; #11,#13,#15 datos reales; #17,#19,#21,#25 para vistas avanzadas |
| #21 | P01 | Distribuciones, escenarios y riesgo | Estadística + Riesgo | #14,#16–#18; coordinar #20 |
| #22 | P02 | F9/F10 ML y ensemble | ML | #16–#18,#21; #14/#19 según features |
| #23 | P03 | F13 scanner/alertas descriptivas | Backend + Patrones + UX | #13,#15; contrato de navegación #20 (I1, no cierre integral) |
| #24 | P04 | F11 bitácora y Centinela | Ingeniería científica + Riesgo | #9,#16,#18; #13/#15 para calidad; #21/#22 para monitoreo avanzado |
| #25 | P05 | F12 agentes IA bajo demanda | Orquestación IA + Seguridad | #20 contrato U7, #23/#24; resultados aptos #17/#19/#21 según consulta |
| #26 | P06 | UAT y validación prospectiva integral | Integración + QA + auditores | #8–#25 según alcance y puertas |
| #27 | P07 | Opciones y derivados, viabilidad | Derivados + Riesgos | #10,#21; posterior, no bloquea UAT I0–I4 |

**Nota sobre dependencias parciales:** #20 es una historia transversal que se entrega por incrementos: contrato y shell de navegación U0–U7 primero, integración de cada vista cuando su proveedor científico esté aprobado. #25 depende del contrato U7 de #20, no de su cierre completo; #20 completa U7 con #25. Igualmente #23 usa contrato U0 y #21 coordina API U4 sin esperar cierre de #20. No hay ciclo de ejecución si se distinguen contratos iniciales de aceptación integral. Las referencias AC-xx de #8–#12 se resuelven por esta tabla. Cada issue tiene alcance, criterios y responsable propuesto.

## 2. Organización por olas y paralelismo

| Ola | Frente científico | Frente datos / ingeniería | Frente visual | Control de salida |
|---|---|---|---|---|
| I0 | #13/#14 sobre candidato real; diseñar protocolo #16/#17 | #8/#9/#10; contratos #11 y #12 | Diseño y contrato #20 con fixtures tras GO | G0, G1 y G2 por componente |
| I1 | #15, diagnóstico descriptivo | API snapshot compartido #20/#9 | U0/U1/U2 y navegación ocho rutas | G4 parcial, sin predicciones |
| I2 | #16/#17 y luego #18 | #24 bitácora inicial, #23 scanner descriptivo | U3 e inteligencia de mercado | G3 por estudio, UAT parcial |
| I3 | #19/#21; #22 si supera baselines | #24 monitor y contratos | U4/U5/U6 | G3/G4 por módulo |
| I4 | Evaluación prospectiva | #25 y #26 integración/QA | U7 y UAT integral | G5 y OWNER |
| Posterior | #27 | Viabilidad sin gasto | Simulador solo si apto | GO separado |

Ruta crítica científica: #8/#9 → #10 → #11/#12 → #13 → #16 → #17 → #18 → #21/#22 (cuando se pretenda usar predicción) → #26. #14 y #15 se coordinan tras datos y núcleo; no se necesita ML para el scanner descriptivo o visor I1. No se garantiza duración ni ahorro hasta medir el trabajo real.

## 3. Reglas de ejecución y revisión

1. OWNER ratifica G0, criterios, visibilidad y alcance de primera ola. Revisión verdaderamente independiente del plan/auditoría: quien escribe no se autoaprueba. El informe previo fue una revisión multidisciplinaria por ChatGPT, no dictamen externo.
2. Director científico fija prioridades y contratos, delega integración a un responsable y no se convierte en cuello de botella. Proponer agentes y sus worktrees solo al ejecutar; no afirmar que están trabajando.
3. Cada issue: diseño y protocolo, implementación autorizada, pruebas, PR con evidencia, revisión ajena al autor, resolución de observaciones, GO correspondiente y verificación posfusión. Un candidato integrado y SHAs exactos; conservar #4/#5 y no duplicar ni fusionar sin sus controles.
4. Hallazgos AC-01..13 permanecen abiertos hasta evidencia. #8 también recoge la decisión de privacidad: el OWNER decidió mantener público por el momento; reconsiderar solo mediante nueva decisión expresa antes de publicar información sensible. Verificar acceso de colaboradores y consecuencias de una eventual modificación para GitHub Actions/cuotas/servicios. Cambiar a privado no retira copias públicas ya existentes. No cambiar sin decisión explícita. Al registrar este backlog el repositorio es público.
5. US$0 nuevas suscripciones; no TradingView ni MCP, no nuevos planes de datos/IA. Credenciales y RAW licenciados fuera de GitHub, resultados agregados sanitizados. No operar dinero real, no inventar estadísticas. Si no se dispone de datos o no hay ventaja validada, mostrar estado honesto y conservar valor descriptivo.
6. No marcar como bloqueante una hipótesis científicamente negativa: los requisitos de calidad y evidencia son diferentes de demostrar ventaja. Modelo no apto permanece experimental/descriptivo/no evaluable. UAT de interfaz no certifica predicción.

## 4. Próximas decisiones

- Ratificar revisión independiente de G0 (#8). Visibilidad pública decidida por OWNER; no confundirla con autorización de publicar datos, secretos o estrategias sensibles. Codex será responsable de ejecución; evaluación de reutilización antes de implementar.
- Priorizar I0 y trabajo visual con fixtures; documentar protocolo científico antes de probar holdout.
- Confirmar acceso Basic/SIP y derechos reales sin contratar nada.
- Acordar definición y criterios cuantitativos de aceptación por objetivo antes de experimentos; no fijar umbrales a posteriori.

Este archivo indexa los issues creados y es una propuesta de coordinación; no reemplaza el roadmap original ni declara trabajos ejecutados.
