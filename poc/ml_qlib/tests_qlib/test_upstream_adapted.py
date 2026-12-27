# Copyright (c) Microsoft Corporation.
# Licensed under the MIT License. See ../licenses/Qlib-MIT.txt
"""Tests adapted from microsoft/qlib at 8a165037314818e6d6b93dc165841e5582063a74.

Sources: tests/data_mid_layer_tests/test_handler.py, test_processor.py and
tests/security/test_mlflow_artifacts.py. Changes: the Quant synthetic panel
replaces the Qlib market dataset, and a SQLite store replaces the file store.
"""
import os
import pickle

import numpy as np
import pandas as pd
import pytest
from qlib.data.dataset.handler import DataHandlerLP
from qlib.data.dataset.processor import ZScoreNorm
from qlib.utils.exceptions import LoadObjectError
from qlib.utils.pickle_utils import restricted_pickle_load
from qlib.workflow import R
from qlib.workflow.recorder import UnsafeArtifactWarning

import qlib_engine


class _ExecutableArtifact:
    def __reduce__(self):
        return os.system, ("echo vulnerable > executed.txt",)


def test_handler_df(adverse, tmp_path):
    df = adverse.features
    dh = DataHandlerLP.from_df(df)
    assert dh._data.equals(df)
    assert dh._infer is dh._data
    assert dh._learn is dh._data
    assert dh.data_loader._data is dh._data
    path = tmp_path / "handler.pkl"
    dh.to_pickle(path, dump_all=True)
    with path.open("rb") as f:
        restored = restricted_pickle_load(f)
    assert restored._data.equals(df)
    assert restored._infer is restored._data
    assert restored._learn is restored._data
    assert "_data" not in restored.data_loader.__dict__


def test_zscore_norm_uses_only_its_window(adverse):
    df = adverse.features.assign(constant=1.0)
    first, last = adverse.sessions[20], adverse.sessions[59]
    norm = ZScoreNorm(fit_start_time=first, fit_end_time=last)
    norm.fit(df)
    window = df.loc[first:last]
    mean, std = np.nanmean(window.values, axis=0), np.nanstd(window.values, axis=0)
    constant = std == 0
    assert constant.any()
    mean[constant], std[constant] = 0, 1
    np.testing.assert_allclose(norm(df.copy()).values, (df.values - mean) / std, rtol=1e-12)


@pytest.fixture
def recorder(qlib_session):
    with R.start(experiment_name="artifact-trust"):
        yield R.get_recorder()


@pytest.mark.parametrize(
    "value",
    [
        pd.Series([1, 2], index=pd.period_range("2024-01", periods=2, freq="M")),
        pd.Series([1, 2], index=pd.IntervalIndex.from_breaks([0, 1, 2])),
        np.ma.array([1, 2, 3], mask=[False, True, False]),
    ],
    ids=["period", "interval", "masked"],
)
def test_real_mlflow_store_roundtrips_data_artifacts(recorder, value):
    recorder.save_objects(**{"data.pkl": value})
    actual = recorder.load_object("data.pkl")
    if isinstance(value, pd.Series):
        pd.testing.assert_series_equal(actual, value)
    else:
        np.testing.assert_array_equal(actual.data, value.data)
        np.testing.assert_array_equal(actual.mask, value.mask)


def test_executable_artifact_is_rejected_without_running(recorder, qlib_session):
    path = qlib_session / "payload.pkl"
    path.write_bytes(pickle.dumps(_ExecutableArtifact()))
    recorder.save_objects(local_path=str(path))
    with pytest.raises(LoadObjectError, match="Forbidden class"):
        recorder.load_object("payload.pkl")
    assert not (qlib_session / "executed.txt").exists()


def test_fitted_objects_need_explicit_trust(recorder, clean):
    norm = qlib_engine.TrainRowsZScoreNorm(clean.features.index[:400])
    recorder.save_objects(**{"norm.pkl": norm})
    with pytest.raises(LoadObjectError, match="Forbidden class"):
        recorder.load_object("norm.pkl")
    with pytest.warns(UnsafeArtifactWarning):
        assert isinstance(recorder.load_object("norm.pkl", trusted=True), qlib_engine.TrainRowsZScoreNorm)


@pytest.mark.parametrize("trusted", ["false", 0, 1, None])
def test_trust_must_be_a_real_boolean(recorder, trusted):
    recorder.save_objects(**{"data.pkl": {"a": 1}})
    with pytest.raises((TypeError, ValueError)):
        recorder.load_object("data.pkl", trusted=trusted)
