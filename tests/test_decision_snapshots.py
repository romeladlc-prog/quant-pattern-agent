"""Snapshots, maturity, folds, freezing and train-only transforms (#16), offline."""
import copy
import json

import numpy as np
import pandas as pd
import pytest

from src.patterns.engine import run_pattern_engine
from src.validation.data_freeze import FreezeError, digest, encoded, read_freeze, write_freeze
from src.validation.decision_snapshots import (SNAPSHOT_COLUMNS, decision_clock, decision_snapshots,
                                               fold_manifest, snapshot_labels, verify_folds)
from src.validation.window_preprocessor import WindowPreprocessor
from synthetic import random_walk

ID = {"data_id": "frz_test", "code_id": "abc", "config_id": "default"}
DELAY = pd.Timedelta(hours=16, minutes=15)  # bar label at 00:00, close plus a 15-minute delay
INFO = {"source": "synthetic", "feed": "none", "adjustment": "raw", "timeframe": "1Day"}


def bars(n=320, seed=5):
    out = random_walk(n, seed)
    out["timestamp"] = pd.bdate_range("2024-01-01", periods=n, tz="America/New_York").tz_convert("UTC")
    return out


def engine(frame):
    return run_pattern_engine("S", "1Day", frame, use_quant=False)


def availability(frame):
    return pd.Series(list(frame.timestamp + DELAY), index=pd.Index(frame.timestamp))


@pytest.fixture(scope="module")
def full():
    frame = bars()
    run = engine(frame)
    return frame, run, decision_snapshots(run.results, availability(frame), ID)


def test_snapshots_exist_for_detection_and_confirmation_and_are_unique(full):
    _, run, snaps = full
    assert set(snaps.kind) == {"detected", "confirmed"}
    assert snaps.snapshot_id.is_unique
    assert snaps.kind.eq("detected").sum() == len(run.events)
    assert snaps.kind.eq("confirmed").sum() == run.events.confirmed_at.notna().sum()
    assert not {"score_max", "is_open", "final_evidence_for", "expired_at", "invalidated_at"} \
        & set(SNAPSHOT_COLUMNS)


@pytest.mark.parametrize("cut", [150, 230, 300])
def test_later_bars_never_change_a_snapshot(full, cut):
    frame, _, snaps = full
    changed = frame.copy()
    noise = np.exp(np.random.default_rng(cut).normal(0, .05, len(frame)-cut))
    for column in ("open", "high", "low", "close"):
        changed.loc[cut:, column] *= noise
    limit = frame.timestamp.iloc[cut-1]
    expected = snaps.loc[snaps.bar_timestamp <= limit].reset_index(drop=True)
    assert len(expected) > 5
    for other in (frame.iloc[:cut], changed):
        mine = decision_snapshots(engine(other).results, availability(other), ID)
        mine = mine.loc[mine.bar_timestamp <= limit].reset_index(drop=True)
        pd.testing.assert_frame_equal(mine, expected, check_exact=True)


def test_detection_snapshot_is_unaffected_by_how_the_episode_ends(full):
    _, run, snaps = full
    first = snaps.loc[snaps.kind.eq("detected")].set_index(["pattern", "episode_id"])
    assert first.state.eq("candidate").all()
    ended = {(r.pattern_name, r.episode_id) for r in run.results
             if r.episode_id is not None and r.state in ("invalidated", "expired")}
    assert ended and all(first.loc[key, "state"] == "candidate" for key in ended)


def test_unknown_or_impossible_availability_fails_closed(full):
    frame, run, _ = full
    known = availability(frame)
    with pytest.raises(ValueError, match="unknown availability"):
        decision_snapshots(run.results, known.iloc[:50], ID)
    with pytest.raises(ValueError, match="before its own"):
        decision_snapshots(run.results, known - pd.Timedelta(days=2), ID)
    with pytest.raises(ValueError, match="identity"):
        decision_snapshots(run.results, known, {"data_id": "x"})


def test_labels_mature_only_after_their_last_bar_is_available(full):
    frame, _, snaps = full
    prices = frame.set_index("timestamp")
    known = availability(frame)
    one = snaps.iloc[[0]]
    i = int(one.bar_index.iloc[0])
    ready = known.iloc[i+5]
    late = snapshot_labels(one, prices, known, 5, ready + pd.Timedelta(seconds=1)).iloc[0]
    exact = snapshot_labels(one, prices, known, 5, ready).iloc[0]
    assert late.status == "mature" and exact.status == "immature" and np.isnan(exact.log_return)
    assert late.log_return == pytest.approx(np.log(prices.close.iloc[i+5]/prices.open.iloc[i+1]))
    assert late.label_start == prices.index[i+1]
    assert late.label_available_at == ready
    # A bar revised or delivered late delays the label.
    delayed = known.copy()
    delayed.iloc[i+3] = ready + pd.Timedelta(days=9)
    row = snapshot_labels(one, prices, delayed, 5, ready + pd.Timedelta(days=1)).iloc[0]
    assert row.status == "immature"
    tail = snapshot_labels(snaps.iloc[[-1]], prices, known, 300, pd.Timestamp("2100-01-01", tz="UTC"))
    assert tail.status.iloc[0] == "immature" and pd.isna(tail.label_available_at.iloc[0])


def test_label_starts_after_the_decision_not_after_the_bar_close():
    """15Min bars with a 16-minute delay: the next bar is already trading when we decide."""
    index = pd.date_range("2025-03-03 14:30", periods=8, freq="15min", tz="UTC")
    prices = pd.DataFrame({"open": np.arange(100., 108.), "close": np.arange(100.5, 108.5)}, index=index)
    known = pd.Series(index + pd.Timedelta(minutes=31), index=index)
    snap = pd.DataFrame({"snapshot_id": ["x"], "ticker": "S", "timeframe": "15Min",
                         "bar_timestamp": index[:1], "decision_at": known.iloc[:1].to_numpy()})
    snap["decision_at"] = pd.to_datetime(snap.decision_at, utc=True)
    late = pd.Timestamp("2026-01-01", tz="UTC")
    row = snapshot_labels(snap, prices, known, 1, late).iloc[0]
    assert row.label_start == index[3] > row.decision_at  # 15:15, decided at 15:01
    assert row.label_available_at > row.decision_at
    assert row.log_return == pytest.approx(np.log(103.5/103))
    assert row.variance == pytest.approx(row.log_return**2)
    changed = prices.copy()
    changed.iloc[:3] *= 5  # nothing traded before the decision matters
    assert snapshot_labels(snap, changed, known, 1, late).log_return.iloc[0] == row.log_return
    # A bar starting at the very instant of the decision is not after it.
    tie = snap.assign(decision_at=index[3])
    assert snapshot_labels(tie, prices, known, 1, late).label_start.iloc[0] == index[4]
    # Five whole bars fit after the decision; a sixth does not exist yet.
    assert snapshot_labels(snap, prices, known, 5, late).status.iloc[0] == "mature"
    assert snapshot_labels(snap, prices, known, 6, late).status.iloc[0] == "immature"
    # Decision revised to after the last bar: no start, no label.
    end = snapshot_labels(snap.assign(decision_at=late), prices, known, 1, late).iloc[0]
    assert end.status == "immature" and pd.isna(end.label_start)


def make_manifest(full, horizon=10, **sizes):
    frame, _, snaps = full
    labels = snapshot_labels(snaps, frame.set_index("timestamp"), availability(frame), horizon,
                             pd.Timestamp("2100-01-01", tz="UTC"))
    d, a = decision_clock(labels)
    return fold_manifest(d, a, ID, **({"train_size": 20, "validation_size": 5, "test_size": 10,
                                       "expanding": True} | sizes))


def test_folds_are_purged_and_json_round_trips(full):
    manifest = make_manifest(full)
    assert manifest["folds"] and sum(f["purged"] for f in manifest["folds"]) > 0
    for f in manifest["folds"]:
        assert f["train_label_max_ms"] < f["validation_start_ms"]
        assert f["validation_label_max_ms"] < f["test_start_ms"]
    verify_folds(json.loads(json.dumps(manifest)))
    assert manifest["manifest_id"] == make_manifest(full)["manifest_id"]


def test_one_immature_label_makes_the_whole_instant_immature():
    when = pd.Timestamp("2025-01-02", tz="UTC")
    labels = pd.DataFrame({"decision_at": [when, when], "status": ["mature", "immature"],
                           "label_available_at": [when + pd.Timedelta(days=1), pd.NaT]})
    assert decision_clock(labels)[1] == [None]


@pytest.mark.parametrize("damage", ["train_label", "immature", "repeat_test", "tamper"])
def test_verifier_rejects_leaky_manifests(full, damage):
    bad = copy.deepcopy(make_manifest(full))
    fold = bad["folds"][-1]
    if damage == "train_label":
        fold["train"].append(fold["validation"][0] - 1)
        bad["label_available_ms"][fold["validation"][0] - 1] = fold["validation_start_ms"]
    elif damage == "immature":
        bad["label_available_ms"][fold["train"][0]] = None
    elif damage == "repeat_test":
        bad["folds"].append(copy.deepcopy(fold))
    if damage == "tamper":
        fold["train"].pop()
    else:
        bad["manifest_id"] = digest(encoded({k: v for k, v in bad.items() if k != "manifest_id"}))
    with pytest.raises(ValueError):
        verify_folds(bad)


def test_freeze_round_trip_identity_and_tampering(tmp_path):
    frame = bars(60)
    first = write_freeze(tmp_path, {"S": frame}, {**INFO, "retrieved_at": "2026-12-27T00:00:00Z"})
    again = write_freeze(tmp_path, {"S": frame}, {**INFO, "retrieved_at": "2027-01-01T00:00:00Z"})
    assert first == again  # download time is not part of the identity
    loaded, manifest = read_freeze(tmp_path, first)
    pd.testing.assert_frame_equal(loaded["S"], frame, check_exact=True, check_dtype=False)
    assert "retrieved_at" not in manifest["info"]
    for unit in ("us", "ns"):  # pandas 2 and 3 default to different resolutions
        other = frame.assign(timestamp=frame.timestamp.dt.as_unit(unit))
        assert write_freeze(tmp_path, {"S": other}, INFO) == first
    revised = frame.copy()
    revised.loc[3, "close"] = np.nextafter(revised.loc[3, "close"], np.inf)
    assert write_freeze(tmp_path, {"S": revised}, INFO) != first
    assert write_freeze(tmp_path, {"S": frame}, {**INFO, "adjustment": "split"}) != first
    path = tmp_path/first/"S.csv"
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(FreezeError, match="changed"):
        read_freeze(tmp_path, first)
    with pytest.raises(FreezeError):
        write_freeze(tmp_path, {"S": frame}, INFO)  # never trusts a damaged copy
    assert not list(tmp_path.glob(".staging-*"))


def test_freeze_refuses_an_index_it_would_lose_and_keeps_text(tmp_path):
    frame = bars(5)
    for lossy in (frame.set_index("timestamp"), frame.iloc[1:], frame.rename_axis("row")):
        with pytest.raises(FreezeError, match="index"):
            write_freeze(tmp_path, {"S": lossy}, INFO)
    text = pd.DataFrame({"code": ["001", "NA", None], "value": [1.5, np.nan, 2.0]})
    loaded, _ = read_freeze(tmp_path, write_freeze(tmp_path, {"S": text}, INFO))
    assert loaded["S"].code.tolist()[:2] == ["001", "NA"] and pd.isna(loaded["S"].code.iloc[2])
    assert loaded["S"].value.isna().tolist() == [False, True, False]


def test_freeze_requires_a_data_description_and_safe_names(tmp_path):
    with pytest.raises(FreezeError, match="adjustment"):
        write_freeze(tmp_path, {"S": bars(5)}, {k: v for k, v in INFO.items() if k != "adjustment"})
    for name in ("../S", ".hidden", "a/b"):
        with pytest.raises(FreezeError):
            write_freeze(tmp_path, {name: bars(5)}, INFO)
    with pytest.raises(FreezeError):
        read_freeze(tmp_path, "frz_../../x")


def test_preprocessor_uses_training_rows_only():
    rng = np.random.default_rng(0)
    train = rng.normal(5, 2, (200, 3))
    train[::7, 1] = np.nan
    prep = WindowPreprocessor().fit(train)
    state = prep.state()
    test = rng.normal(500, 90, (50, 3))
    test[0, 0] = np.nan
    out = prep.transform(test)
    assert prep.state() == state and out[0, 0] == 0 and out.max() <= 10
    assert np.median(prep.transform(train)[:, 0]) == pytest.approx(0)
    with pytest.raises(ValueError, match="no finite training"):
        WindowPreprocessor().fit(np.full((5, 1), np.nan))
    with pytest.raises(RuntimeError):
        WindowPreprocessor().transform(train)
