# POC visual de Quant V2 (#20)

Experimental y aislado. No conecta con Alpaca, no expone claves, no sustituye app.py ni el motor científico. Usa fixtures deterministas NVDA/AMD, 1D/1H (fechas artificiales, no sesiones reales) y 1000/10000 barras; velas, volumen, media móvil causal, replay paso a paso, nivel horizontal y línea de tendencia guardados localmente por contexto, ocho rutas visuales (solo resumen implementado). Dibujos desactivados/ocultos durante replay para impedir contaminación por anotaciones retrospectivas. No es una prueba causal del backend.

Desde poc/visual, con Node 22.12+: npm test (sin instalar dependencias), npm install --ignore-scripts --no-audit --no-fund, npm run dev (localhost), npm run build. Dependencias directas fijadas; lockfile reproducible y revisión transitiva/licencias pendientes antes de integración. Sin CDN ni peticiones de datos durante la ejecución. No usar como terminal real.

## Procedencia

src/vendor/replay.ts y src/vendor/drawingEngine.ts copiados sin modificaciones de OpenTerminalUI, commit 6800518578528e28a1849773d079f7ae5406662a, frontend/src/shared/chart/; MIT original en licenses/OpenTerminalUI-MIT.txt. Lightweight Charts 5.1.0 como dependencia Apache-2.0, atribución visible. Código de integración nuevo; no se importaron logos, fuentes, datos, backend, trading ni binarios de terceros. Verificar avisos/licencias transitivas antes de redistribuir build.

Pendientes: prueba interactiva real en navegador, benchmark, Fibonacci, sync multipanel, API/snapshot, overlay de modelos existentes, controles de calendario y disponibilidad, revisión independiente. No existe GO de fusión. Codex continúa sobre esta rama o candidata sucesora sin perder cambios.
