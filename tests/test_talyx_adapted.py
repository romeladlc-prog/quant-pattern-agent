"""Tests adapted from TalyxTerminal for the components reused in #16.

Copyright 2026 the TalyxTerminal authors, Apache License 2.0
(licenses/TalyxTerminal-Apache-2.0.txt), commit
d24906dfe47a4798a931ce7824e06b8b2844c7d5. Sources in tests/unit:
test_quant_b2_signal.py (c8 tabular split and preprocessing),
test_quant_signal_alloc_review_fixes.py (sa6 purge gap) and
test_quant_freeze_repair.py (corrupted material).

Changed for Quant: daily UTC-millisecond clocks replace the Talyx panel, the
Quant functions and errors replace the originals, comparisons are strict, and
the LightGBM, formula and SQLite sections are left out.
"""
import numpy as np
import pandas as pd
import pytest

from src.validation.data_freeze import FreezeError, read_freeze, write_freeze
from src.validation.decision_snapshots import fold_manifest, verify_folds
from src.validation.window_preprocessor import WindowPreprocessor

DAY = 86_400_000
ID = {"data_id": "d", "code_id": "c", "config_id": "k"}


def clock(bars, settle):
    decisions = [i*DAY for i in range(bars)]
    return decisions, [t + settle*DAY if i + settle < bars else None for i, t in enumerate(decisions)]


def test_c8_timestamp_split():
    manifest = fold_manifest(*clock(220, 6), ID, train_size=80, validation_size=20, test_size=20)
    assert len(manifest["folds"]) >= 4
    verify_folds(manifest)
    for fold in manifest["folds"]:
        assert fold["train_label_max_ms"] < fold["validation_start_ms"]
        assert fold["validation_label_max_ms"] < fold["test_start_ms"]


def test_c8_preprocessing_ignores_test_outliers():
    rng = np.random.default_rng(11)
    prep = WindowPreprocessor().fit(rng.normal(0.0, 1.0, (200, 4)))
    test = rng.normal(0.0, 1.0, (50, 4))
    before, plain = prep.medians_.copy(), prep.transform(test)
    wild = test.copy()
    wild[0, :] = 1e9
    assert np.array_equal(prep.medians_, before)
    np.testing.assert_allclose(plain[1:], prep.transform(wild)[1:], atol=1e-12)


def test_sa6_huge_purge_gap_leaves_no_fold():
    manifest = fold_manifest(*clock(120, 80), ID, train_size=80, validation_size=1, test_size=20)
    assert manifest["folds"] == []


def test_corrupted_material_cannot_be_used_as_current(tmp_path):
    frame = pd.DataFrame({"timestamp": pd.to_datetime([1], unit="ms", utc=True), "close": [1.0]})
    info = {"source": "test", "feed": "none", "adjustment": "raw", "timeframe": "1Day"}
    freeze_id = write_freeze(tmp_path, {"s": frame}, info)
    (tmp_path/freeze_id/"s.csv").write_bytes(b"broken")
    with pytest.raises(FreezeError, match="changed"):
        read_freeze(tmp_path, freeze_id)
    with pytest.raises(FreezeError, match="changed"):
        write_freeze(tmp_path, {"s": frame}, info)
    (tmp_path/freeze_id/"manifest.json").write_bytes(b"{}")
    with pytest.raises(FreezeError, match="manifest changed"):
        read_freeze(tmp_path, freeze_id)
