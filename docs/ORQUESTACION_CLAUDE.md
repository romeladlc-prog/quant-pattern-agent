# Orquestación operativa Claude — propuesta inicial

Vigencia: decisión OWNER 26/12/2026, issue #6 comentario 8106969953. Este archivo concreta la organización inicial; no constituye evidencia de agentes ejecutándose.

## Configuración
CLAUDE.md es breve y permanente; STATUS.md es el punto de reanudación. Los agentes de .claude/agents/ son definiciones de Claude Code, no hilos ya iniciados. El coordinador es la sesión principal, con Opus 5.6 si disponible; Director estratégico solo ante decisiones complejas, sin intermediario obligatorio. Alias model: opus y haiku son configuraciones válidas, pero no fijan una versión concreta: comprobar modelo efectivo, variables de override y capacidad de concurrencia del entorno antes de lanzar. Si Haiku no está disponible, usar scripts o informar; no subir silenciosamente todo a Opus. No adquirir cuotas/API nuevas. Referencia: https://code.claude.com/docs/en/sub-agents .

## Trabajo y contexto
Activar inicialmente lector Haiku y especialistas datos, ciencia, frontend y backend según tareas listas; auditores se invocan al tener evidencia revisable. No mantener agentes ociosos. No ejecutar dos coordinadores que asignen la misma tarea. Un responsable por issue y archivos; reservas explícitas en issue #6 y/o issue de trabajo; rama aislada y SHA base. No incluir todos los documentos en todos los prompts: lectura selectiva, referencias exactas, resumen de cambios, cachear por SHA cuando sea útil. Los lectores no deciden cuestiones críticas. Scripts para git, CI y métricas. No confundir memoria compartida en GitHub con ventana de contexto compartida automáticamente.

## Ola inicial
**La primera orden de trabajo es reutilizar los repositorios ya evaluados:** aplicar [ARRANQUE_REUTILIZACION.md](ARRANQUE_REUTILIZACION.md) antes de desarrollar funciones equivalentes desde cero. Los frentes pueden empezar simultáneamente tras verificar el contexto mínimo.
- Datos #10–#12: acceso Basic SIP/IEX autorizado, calendario y contratos point-in-time. Ciencia #13/#14: preservar PR #4/#5, protocolo y validaciones; sincronizar con datos antes de aceptar real.
- Frontend #20: continuar #28, navegador, dibujos/Fibonacci, benchmark, lock y licencias. Backend: contrato API/snapshot y fixtures, sin duplicar cálculo.
- Coordinador #9: línea base, dependencias, integrar candidatos revisados sin fusionar main hasta aceptación. Auditoría #8: revisión independiente de plan, licencias y criterios; ciencia y QA independientes del autor. #16: purga y snapshots; #22/Qlib no bloquea I1.
- Primer objetivo UAT local: U0/U1/U2 con resultados aptos y 8 rutas; pendientes visibles, sin simular predicciones reales.

## Handoff mínimo
Issue | tarea/estado | base/head SHA | rutas | pruebas y resultados | evidencia | dependencias/bloqueantes | siguiente acción. Registrar en GitHub; el coordinador actualiza STATUS.md con referencias, sin copiar informes largos. Evitar múltiples editores simultáneos del estado. Revisar por delta y por SHA. Al terminar tarea, entregar evidencia y solicitar otra lista; no esperar orden para cambios menores autorizados.

## Medición y ajuste
Registrar tiempo activo/espera, trabajo rehecho, duración de CI, tiempo de revisión e integración, agentes útiles simultáneos y consumo cuando el entorno lo exponga. Comparar por tareas de tamaño semejante; aumentar concurrencia solo si reduce ruta crítica sin degradar calidad. Meta exploratoria: reducir 50% tiempo, no garantía. Si límites de uso o integración son cuello de botella, reducir agentes, reutilizar contexto y ejecutar pruebas deterministas antes que LLM. Mantener controles de auditoría y aceptación. No inventar métricas de tokens.
