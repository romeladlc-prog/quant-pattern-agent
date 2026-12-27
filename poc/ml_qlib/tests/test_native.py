"""Checks of the shared contract, the scikit-learn engine and the direct MLflow log."""
import sqlite3
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

import tracking
from contract import (
    TemporalSplit, assert_purged, frame_hash, make_folds, make_panel, read_fold_manifest, score, write_fold_manifest,
)
from native_engine import fit_predict, fit_predict_mean


@pytest.fixture(params=[False, True], ids=["clean", "adverse"])
def panel(request):
    return make_panel(adverse=request.param)


def test_folds_are_purged_and_not_empty(panel):
    folds = make_folds(panel)
    assert len(folds) >= 5
    for fold in folds:
        assert_purged(panel, fold)


def test_late_labels_leave_a_hole_inside_the_training_block():
    folds = make_folds(make_panel(adverse=True))
    assert any(set(range(min(f.train), max(f.train))) - set(f.train) for f in folds)


def test_future_does_not_change_past_predictions(panel):
    fold = make_folds(panel)[0]
    expected = fit_predict(panel, fold)
    cut = panel.sessions[fold.test[-1]]
    features, label = panel.features.copy(), panel.label.copy()
    features[features.index.get_level_values(0) > cut] = 1e6
    # Labels not mature at the first test decision are unknown when the model is fitted.
    immature = [
        i for i, t in enumerate(panel.label_available_ms) if t is None or t >= panel.decisions_ms[fold.test[0]]
    ]
    label.loc[panel.rows(immature)] = 1e6
    pd.testing.assert_series_equal(fit_predict(replace(panel, features=features, label=label), fold), expected, check_exact=True)


def test_leaky_fold_is_rejected(panel):
    fold = make_folds(panel)[0]
    touching = TemporalSplit(tuple(range(fold.validation[0])), fold.validation, fold.test)
    with pytest.raises(ValueError, match="not mature"):
        assert_purged(panel, touching)


def test_manifest_round_trip_and_foreign_clock(panel, tmp_path):
    folds = make_folds(panel)
    path = tmp_path / "folds.json"
    write_fold_manifest(path, panel, folds)
    assert read_fold_manifest(path, panel) == folds
    with pytest.raises(ValueError, match="another decision clock"):
        read_fold_manifest(path, make_panel(adverse=False, n_sessions=299))


def test_missing_features_are_reported_as_not_evaluable():
    panel = make_panel(adverse=True)
    fold = make_folds(panel)[0]
    missing = int(panel.features.loc[panel.rows(fold.test)].isna().any(axis=1).sum())
    assert missing > 0
    assert score(fit_predict(panel, fold), panel.label)["n_not_evaluable"] == missing


def test_ridge_recovers_the_planted_signal(panel):
    ridge = pd.concat([fit_predict(panel, f) for f in make_folds(panel)])
    mean = pd.concat([fit_predict_mean(panel, f) for f in make_folds(panel)]).loc[ridge.index]
    assert score(ridge, panel.label)["mse"] < score(mean.where(ridge.notna()), panel.label)["mse"]


def test_frame_hash_sees_values_index_and_names():
    s = pd.Series([1.0, 2.0], index=[0, 1], name="score")
    assert frame_hash(s) == frame_hash(s.copy())
    assert len({frame_hash(x) for x in (s, s + np.array([0, 1e-15]) * 4, s.rename("other"), s.set_axis([0, 2]))}) == 4


def test_frame_hash_ignores_how_pandas_stores_dates(panel):
    dates = panel.sessions[:5]
    for index in (dates, pd.MultiIndex.from_product([dates, ["A", "B"]])):
        hashes = set()
        for unit in ("us", "ns"):
            stored = index.as_unit(unit) if index.nlevels == 1 else index.set_levels(index.levels[0].as_unit(unit), level=0)
            hashes.add(frame_hash(pd.Series(1.0, index=stored, name="x")))
        assert len(hashes) == 1


def test_constant_prediction_has_no_ic(panel):
    assert "ic" not in score(fit_predict_mean(panel, make_folds(panel)[0]), panel.label)


def test_mlflow_round_trip_and_tamper_detection(tmp_path):
    panel = make_panel(adverse=True)
    prediction = fit_predict(panel, make_folds(panel)[0])
    metrics = score(prediction, panel.label)
    run_id = tracking.record(tmp_path, {"engine": "sklearn", "alpha": 1.0}, metrics, prediction)
    manifest, stored, loaded = tracking.load(tmp_path, run_id)
    assert manifest["engine"] == "sklearn" and stored == pytest.approx(metrics, abs=0)
    pd.testing.assert_series_equal(loaded, prediction, check_exact=True, check_freq=False)

    artifact = next(tmp_path.rglob("prediction.parquet"))
    (loaded + 1).to_frame().to_parquet(artifact)
    with pytest.raises(ValueError, match="does not match its manifest"):
        tracking.load(tmp_path, run_id)


def test_failed_run_is_marked_failed(tmp_path):
    with pytest.raises(Exception):
        tracking.record(tmp_path, {"engine": "sklearn"}, {"mse": "not a number"}, pd.Series([1.0], name="score"))
    with sqlite3.connect(tmp_path / "mlflow.db") as db:
        assert db.execute("select status from runs").fetchall() == [("FAILED",)]
