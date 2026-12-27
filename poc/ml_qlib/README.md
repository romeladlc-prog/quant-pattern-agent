# POC-ML: Qlib frente a scikit-learn y MLflow directo (#22, #24)

Prueba aislada con datos sintéticos. No usa datos de mercado, no publica predicciones y no toca el núcleo de Quant ni sus `requirements*.txt`.

## Decisión propuesta

**No adoptar Qlib. Usar scikit-learn y MLflow directo.** Qlib da las mismas predicciones, pero exige más código y más dependencias, sin ventaja medida. Esto se comprobó solo con Ridge. Además, sus ventanas y su generador de periodos no tienen en cuenta cuándo maduró de verdad cada etiqueta.

| Componente de Qlib | Resultado | Decisión |
|---|---|---|
| `LinearModel` (Ridge) | Llama a `sklearn.linear_model.Ridge`. Diferencia máxima con scikit-learn: 2e-17. | No adoptar: no añade nada. |
| `StaticDataLoader`, `DatasetH` | Funcionan sin proveedor de datos. Con ventanas `[inicio, fin]` entrenan con etiquetas que aún no habían madurado si alguna llega tarde. Con filas explícitas son correctos, pero hace falta un adaptador. | No adoptar. |
| `ZScoreNorm` | Se ajusta por ventana e incluye filas purgadas. Hizo falta una subclase. | No adoptar: `StandardScaler` basta. |
| `RollingGen` | Con etiquetas a tiempo, `trunc_days` protege el bloque de prueba. Si entrenamiento y validación son contiguos en la plantilla, no los separa: incumplen las 7 tareas. Un hueco de 6 sesiones en la plantilla lo corrige y se conserva al desplazar. Ni el hueco ni `trunc_days` cubren etiquetas que maduran tarde. | No adoptar. Se usa `purged_splits` (#28). |
| `MLflowRecorder` | Guarda y recupera bien. Copia siempre `git diff` del directorio de trabajo dentro de cada ejecución, sin opción para evitarlo, y guarda las predicciones en pickle. | No adoptar: `tracking.py` usa MLflow directo. |
| Carga restringida de pickle | Rechaza un artefacto ejecutable sin ejecutarlo. | Buena idea. Quant la evita guardando Parquet y JSON. |

Convendría repetir la evaluación si Quant necesitara varias familias de modelos o cartera transversal. Este POC no las midió.

## Resultados medidos

Linux, Python 3.12, un hilo, 7 folds, mediana de 5 repeticiones. Detalle en [results/comparison.json](results/comparison.json).

| | scikit-learn | Qlib |
|---|---|---|
| Paquetes instalados | 90 | 196 |
| Tamaño del entorno | 670 MiB | 1089 MiB |
| Importación | 0,7 s | 1,6 s |
| Ajuste y predicción | 0,04–0,05 s | 0,09 s |
| Memoria máxima | 213 MiB | 262 MiB |
| Líneas de código del motor | 22 | 33 |

- La columna de scikit-learn incluye MLflow, que es la mayor parte de ese entorno.
- Repetir la ejecución da el mismo hash de predicciones en los dos motores.
- scikit-learn da predicciones idénticas con pandas 3.1.2 y con pandas 2.3.3.
- Instalar Qlib junto a `requirements.txt` baja pandas de 3.1.2 a 2.3.3, porque Qlib exige `mlflow<3.13`. MLflow solo, sin Qlib, no cambia ninguna versión de Quant.
- Las métricas (MSE, MAE, IC) solo comprueban la tubería. La señal está puesta a mano en el panel, así que no dicen nada sobre el mercado.

## Hallazgos útiles para otros frentes

- **Hash de datos:** pandas 3 guarda fechas en microsegundos y pandas 2 en nanosegundos, así que `hash_pandas_object` da otro hash para los mismos datos. `frame_hash` lo normaliza.
- **Repetibilidad exacta:** pandas puede devolver la matriz en distinto orden de memoria y el último decimal cambia. El motor fija ese orden.
- **Telemetría:** MLflow envía eventos de uso a un servidor externo por defecto. `tracking.py` la desactiva antes de importar MLflow.

## Archivos

- `contract.py`: panel sintético, folds de `purged_splits`, manifiesto de folds, hash y métricas.
- `native_engine.py` y `qlib_engine.py`: el mismo modelo en cada motor.
- `tracking.py`: registro de experimentos con MLflow directo sobre SQLite local.
- `compare.py` y `run_engine.py`: comparación en procesos separados.
- `tests/`: no necesita Qlib. `tests_qlib/`: paridad, límites y pruebas adaptadas de Qlib.

El manifiesto de folds es un JSON con `decisions_ms`, `label_available_ms` y `folds` (`train`, `validation` y `test` como índices). Al leerlo se vuelve a comprobar la purga.

## Procedencia y licencia

- Origen: [microsoft/qlib](https://github.com/microsoft/qlib/tree/8a165037314818e6d6b93dc165841e5582063a74), licencia MIT, copia en [licenses/Qlib-MIT.txt](licenses/Qlib-MIT.txt).
- Código adaptado: solo `tests_qlib/test_upstream_adapted.py`, a partir de `test_handler.py`, `test_processor.py` y `test_mlflow_artifacts.py`. Cambios: panel sintético en lugar del mercado de Qlib y SQLite en lugar de archivos.
- Lo demás se usa como dependencia instalada, no copiada.
- Pruebas propias de Qlib ejecutadas en este SHA (datos, seguridad, registro y flujo): 547 pasan, 22 se omiten y 11 no se completan. Las 11 fallan porque falta PyTorch, que es opcional y no se instaló.

## Reproducir

Desde `poc/ml_qlib`, con Python 3.12:

```bash
python -m venv /tmp/native && /tmp/native/bin/pip install --require-hashes -r requirements-native.txt
python -m venv /tmp/qlib && /tmp/qlib/bin/pip install --require-hashes -r requirements-qlib.txt
SETUPTOOLS_SCM_PRETEND_VERSION=0.9.9.dev0 /tmp/qlib/bin/pip install --no-deps --no-build-isolation \
  "git+https://github.com/microsoft/qlib@8a165037314818e6d6b93dc165841e5582063a74"

/tmp/native/bin/python -m pytest -q tests
/tmp/qlib/bin/python -m pytest -q tests tests_qlib
/tmp/native/bin/python compare.py --native-python /tmp/native/bin/python --qlib-python /tmp/qlib/bin/python
```

Para regenerar los bloqueos: `uv pip compile --universal --python-version 3.12 --generate-hashes`, con `requirements-native.in` o con `requirements-qlib.in` más el `pyproject.toml` de Qlib en el SHA indicado.

## Límites

- No se probó en Windows. Qlib en este SHA compila extensiones de C++ y allí necesitaría un compilador.
- Solo se comparó Ridge. LightGBM y la regresión logística quedan pendientes.
- La disponibilidad de etiquetas es por fecha, como en `purged_splits`, no por activo.
