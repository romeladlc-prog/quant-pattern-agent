"""Experiment log (#24): the same run recorded with MLflow directly.

Local SQLite store, no server. Predictions are stored as Parquet, so nothing
has to be unpickled to audit a run. The manifest is the source of truth and
MLflow only indexes it.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

# MLflow sends usage events to config.mlflow-telemetry.io unless this is set before import.
os.environ["MLFLOW_DISABLE_TELEMETRY"] = "true"

import pandas as pd  # noqa: E402
from mlflow import MlflowClient  # noqa: E402

from contract import frame_hash  # noqa: E402

EXPERIMENT = "quant-poc-ml-synthetic"


def _client(store: Path) -> MlflowClient:
    store.mkdir(parents=True, exist_ok=True)
    return MlflowClient(tracking_uri=f"sqlite:///{(store / 'mlflow.db').as_posix()}")


def record(store: Path, manifest: dict, metrics: dict[str, float], prediction: pd.Series) -> str:
    client = _client(store)
    found = client.get_experiment_by_name(EXPERIMENT)
    experiment_id = (
        found.experiment_id
        if found
        else client.create_experiment(EXPERIMENT, artifact_location=(store / "artifacts").resolve().as_uri())
    )
    run = client.create_run(experiment_id, run_name=manifest["engine"])
    run_id = run.info.run_id
    try:
        manifest = {**manifest, "prediction_sha256": frame_hash(prediction)}
        for key, value in manifest.items():
            client.log_param(run_id, key, value if isinstance(value, (str, int, float)) else json.dumps(value))
        for key, value in metrics.items():
            client.log_metric(run_id, key, value)
        with tempfile.TemporaryDirectory() as tmp:
            prediction.to_frame().to_parquet(Path(tmp) / "prediction.parquet")
            (Path(tmp) / "manifest.json").write_text(json.dumps(manifest, sort_keys=True, indent=1), encoding="utf-8")
            client.log_artifacts(run_id, tmp)
    except BaseException:
        client.set_terminated(run_id, "FAILED")
        raise
    client.set_terminated(run_id, "FINISHED")
    return run_id


def load(store: Path, run_id: str) -> tuple[dict, dict[str, float], pd.Series]:
    """Read a run back and fail if its prediction no longer matches the manifest."""
    client = _client(store)
    run = client.get_run(run_id)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(client.download_artifacts(run_id, "", tmp))
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        prediction = pd.read_parquet(folder / "prediction.parquet")["score"]
    if frame_hash(prediction) != manifest["prediction_sha256"]:
        raise ValueError(f"prediction of run {run_id} does not match its manifest")
    if run.data.params["prediction_sha256"] != manifest["prediction_sha256"]:
        raise ValueError(f"manifest of run {run_id} does not match the tracking store")
    return manifest, run.data.metrics, prediction
