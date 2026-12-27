"""Qlib against scikit-learn on the same panel, folds and metrics, and its limits."""
import subprocess

import numpy as np
import pandas as pd
import pytest
from qlib.contrib.eva.alpha import calc_ic
from qlib.workflow import R
from qlib.workflow.task.gen import RollingGen

import native_engine
import qlib_engine
import tracking
from contract import HORIZON, TemporalSplit, assert_purged, make_folds, score

TOLERANCE = 1e-12


def assert_same(actual, expected):
    pd.testing.assert_series_equal(actual, expected, check_exact=False, rtol=0, atol=TOLERANCE)


@pytest.mark.parametrize("name", ["clean", "adverse"])
def test_ridge_parity_on_quant_folds(name, request):
    panel = request.getfixturevalue(name)
    for fold in make_folds(panel):
        assert_same(qlib_engine.fit_predict(panel, fold), native_engine.fit_predict(panel, fold))


def test_windows_match_only_when_every_label_is_on_time(clean, adverse):
    for fold in make_folds(clean):
        assert_same(qlib_engine.fit_predict_windows(clean, fold), native_engine.fit_predict(clean, fold))

    leaking = 0
    for fold in make_folds(adverse):
        inside = range(min(fold.train), max(fold.train) + 1)
        start = adverse.decisions_ms[fold.test[0]]
        immature = [i for i in inside if adverse.label_available_ms[i] >= start]
        gap = (qlib_engine.fit_predict_windows(adverse, fold) - native_engine.fit_predict(adverse, fold)).abs().max()
        if immature:
            leaking += 1
            assert gap > 1e-5
    assert leaking > 0


def test_engine_does_not_modify_the_panel(adverse):
    features, label = adverse.features.copy(), adverse.label.copy()
    qlib_engine.fit_predict(adverse, make_folds(adverse)[0])
    pd.testing.assert_frame_equal(adverse.features, features, check_exact=True)
    pd.testing.assert_series_equal(adverse.label, label, check_exact=True)


def test_ic_matches_qlib(clean):
    prediction = native_engine.fit_predict(clean, make_folds(clean)[0])
    ic, rank_ic = calc_ic(prediction, clean.label.loc[prediction.index])
    ours = score(prediction, clean.label)
    assert ours["ic"] == pytest.approx(ic.mean(), abs=TOLERANCE)
    assert ours["rank_ic"] == pytest.approx(rank_ic.mean(), abs=TOLERANCE)


def rolling_blocks(sessions, rtype, gap):
    """Positions of each RollingGen task whose template leaves `gap` sessions before validation."""
    # Upstream asserts if a segment starts at the first session of the calendar, hence position 1.
    task = {"dataset": {"kwargs": {"segments": {
        "train": (sessions[1], sessions[119 - gap]),
        "valid": (sessions[120], sessions[139]),
        "test": (sessions[140], sessions[279]),
    }}}}
    # horizon + 1 is what qlib/contrib/rolling/base.py uses.
    tasks = RollingGen(step=20, rtype=rtype, trunc_days=HORIZON + 1).generate(task)
    assert len(tasks) == 7
    blocks = []
    for generated in tasks:
        segments = generated["dataset"]["kwargs"]["segments"]
        blocks.append(TemporalSplit(*(
            tuple(range(sessions.get_loc(segments[k][0]), sessions.get_loc(segments[k][1]) + 1))
            for k in ("train", "valid", "test")
        )))
    return blocks


ROLLING_TYPES = pytest.mark.parametrize("rtype", [RollingGen.ROLL_SD, RollingGen.ROLL_EX])


@ROLLING_TYPES
def test_rolling_gen_leaves_contiguous_train_and_validation_unpurged(qlib_session, clean, rtype):
    for block in rolling_blocks(clean.sessions, rtype, gap=0):
        # The leak stays between train and validation: the test block is protected by trunc_days.
        assert clean.label_available_ms[block.validation[-1]] < clean.decisions_ms[block.test[0]]
        with pytest.raises(ValueError, match="not mature"):
            assert_purged(clean, block)


@ROLLING_TYPES
def test_rolling_gen_keeps_a_template_gap_that_purges_on_time_labels(qlib_session, clean, rtype):
    for block in rolling_blocks(clean.sessions, rtype, gap=HORIZON + 1):
        assert_purged(clean, block)


@ROLLING_TYPES
def test_template_gap_does_not_cover_late_labels(qlib_session, adverse, rtype):
    block = rolling_blocks(adverse.sessions, rtype, gap=HORIZON + 1)[0]
    with pytest.raises(ValueError, match="not mature"):
        assert_purged(adverse, block)
    # Here the training labels mature after the test block has started.
    assert max(adverse.label_available_ms[i] for i in block.train) >= adverse.decisions_ms[block.test[0]]


def test_recorder_stores_the_same_run_but_copies_uncommitted_code(qlib_session, clean):
    subprocess.run("git init -q . && echo TOKEN=fake > local.txt && git add -N local.txt",
                   shell=True, check=True, cwd=qlib_session)
    prediction = native_engine.fit_predict(clean, make_folds(clean)[0])
    metrics = score(prediction, clean.label)
    with R.start(experiment_name="poc"):
        R.log_metrics(**metrics)
        R.save_objects(**{"pred.pkl": prediction.to_frame()})
        recorder_id = R.get_recorder().id
    recorder = R.get_recorder(recorder_id=recorder_id, experiment_name="poc")
    assert recorder.list_metrics() == pytest.approx(metrics, abs=0)
    pd.testing.assert_series_equal(recorder.load_object("pred.pkl")["score"], prediction, check_exact=True)

    # No option disables this copy: git diff of the working directory goes into the run.
    diff = recorder.client.download_artifacts(recorder_id, "code_diff.txt")
    assert "TOKEN=fake" in open(diff, encoding="utf-8").read()
    # The direct log stores only what it is given.
    store = qlib_session / "direct"
    tracking.record(store, {"engine": "sklearn"}, metrics, prediction)
    assert sorted(p.name for p in (store / "artifacts").rglob("*") if p.is_file()) == ["manifest.json", "prediction.parquet"]


def test_unknown_features_give_no_prediction(adverse):
    fold = make_folds(adverse)[0]
    missing = adverse.features.loc[adverse.rows(fold.test)].isna().any(axis=1)
    assert missing.any()
    np.testing.assert_array_equal(qlib_engine.fit_predict(adverse, fold).isna(), missing)
