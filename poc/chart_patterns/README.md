# POC: reutilización para el motor chartista

Mide bibliotecas externas de figuras chartistas con el mismo criterio. **No es código de producción**, no cambia `src/` ni las dependencias de Quant y no contiene código de terceros: los repositorios se clonan fuera, en el SHA de `repos.json`.

```bash
python -m venv venv-chart && venv-chart/bin/pip install -r poc/chart_patterns/requirements.txt
python poc/chart_patterns/fetch_repos.py /ruta/fuera/de/quant
export CHART_REPOS=/ruta/fuera/de/quant
python -m pytest poc/chart_patterns/test_poc.py -q
python poc/chart_patterns/run_synthetic.py --out sintetico.json
python poc/chart_patterns/run_trendlines.py --out lineas.json
python poc/chart_patterns/run_talib.py --out talib.json
python poc/chart_patterns/run_real.py --csv-dir CARPETA_CSV --out real.json
```

| Archivo | Qué hace |
|---|---|
| `synth.py` | Figuras sintéticas con verdad conocida, casi-figuras y paseos aleatorios |
| `adapters.py` | Llama a cada biblioteca sin modificarla y con sus valores por defecto |
| `causal_geometry.py` | Prototipo desechable sobre los swings causales de Quant |
| `evaluate.py` | Repetición barra a barra, emparejamiento y métricas |
| `run_*.py` | Mediciones sintética, de líneas, de velas y con barras reales |

Informe: `docs/chartismo/`. Los datos reales no se suben; solo agregados.
