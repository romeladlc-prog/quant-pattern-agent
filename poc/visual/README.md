# Visor de Quant V2 (#20)

Visor local de solo lectura sobre el motor actual de Quant. Con las claves de Alpaca en el `.env` de la raíz abre datos SIP reales. Sin claves usa un simulador, cuyos precios de NVDA y AMD son inventados. No sustituye a `app.py`.

## Usarlo

Con Python 3.12 y Node 22.12 o posterior, desde la raíz del repositorio:

```
pip install -r requirements-viewer.txt
npm --prefix poc/visual ci --ignore-scripts
npm --prefix poc/visual run build
python -m src.viewer.api
```

Abre http://127.0.0.1:8765. Con datos reales, la primera carga de cada activo tarda cerca de un minuto. Los demás marcos se calculan mientras tanto.

## Qué hay

- Resumen, Estructuras y patrones, y Laboratorio estadístico funcionan. Las otras cinco vistas dicen de qué issue dependen y no muestran resultados.
- El replay oculta todo lo publicado después de la fecha elegida, incluidos los dibujos hechos más tarde.
- Doce herramientas de dibujo, entre ellas retroceso y extensión de Fibonacci, con ratón o teclado. Se guardan en el navegador, por activo.

El formato de los datos está en [docs/VIEWER_CONTRACT.md](../../docs/VIEWER_CONTRACT.md). La procedencia del código reutilizado está en [docs/V2_REUSE_POC.md](../../docs/V2_REUSE_POC.md) y, archivo por archivo, en `vendor-manifest.json`.

## Pruebas

Desde `poc/visual`:

| Orden | Comprueba |
|---|---|
| `npm run typecheck` y `npm test` | tipos, pruebas propias y pruebas heredadas de los repositorios de origen |
| `npm run vendor:check` | que las copias literales no cambiaron |
| `npm run licenses` | licencias de todas las dependencias y avisos al día |
| `npm run e2e` | el visor en Chromium con la API real; requiere `npm run build`. `PYTHON` indica el intérprete |
| `npm run bench` | velocidad con 1.000 y 10.000 barras; requiere `npm run build` |
