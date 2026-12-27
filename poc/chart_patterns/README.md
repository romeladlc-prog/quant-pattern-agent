# POC: reutilización para el motor chartista

Mide bibliotecas externas de figuras chartistas con el mismo criterio. **No es código de producción**, no cambia `src/` ni las dependencias de Quant y no contiene código de terceros: los repositorios se clonan fuera, en el SHA de `repos.json`.

```bash
python -m venv venv-chart && venv-chart/bin/pip install -r poc/chart_patterns/requirements.txt
python poc/chart_patterns/fetch_repos.py /ruta/fuera/de/quant
export CHART_REPOS=/ruta/fuera/de/quant
sh poc/chart_patterns/build_cprl.sh   # opcional: C++ con Boost, para ChartPatternRecognitionLib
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
| `cprl_bridge.cpp`, `build_cprl.sh` | Puente para ejecutar ChartPatternRecognitionLib sin modificarla |
| `run_control.py` | Control: la relación con velas desordenadas no mide si hay figuras |
| `estimate.py` | Aritmética de las horas del informe |
| `results/` | Resultados agregados que cita el informe |
| `run_*.py` | Mediciones sintética, de líneas, de velas y con barras reales |

`chart_patterns (zeta)` tarda unos 30 s por cada 1.000 barras: medirlo aparte con `--per-pattern 4 --near-miss 3 --walks 10`. ChartPatternRecognitionLib se añadió después de la medición con datos reales y no está en ella.

Informe: `docs/chartismo/`. Los datos reales no se suben; solo agregados.
