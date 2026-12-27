"""Shared contract of the ML POC (#22/#24): synthetic panel, purged folds, metrics.

Both engines (scikit-learn and Qlib) receive exactly the objects built here.
Everything is synthetic; nothing produced by this POC is a market prediction.
"""
from __future__ import annotations

import hashlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from src.validation.point_in_time_splits import TemporalSplit, purged_splits  # noqa: E402  (PR #28, unmodified)

HORIZON = 5
ALPHA = 1.0
SPLIT_SIZES = {"train_size": 120, "validation_size": 20, "test_size": 20}


@dataclass(frozen=True)
class Panel:
    """One row per (datetime, instrument); `sessions[i]` is decision `decisions_ms[i]`."""

    features: pd.DataFrame
    label: pd.Series
    sessions: pd.DatetimeIndex
    decisions_ms: tuple[int, ...]
    label_available_ms: tuple[int | None, ...]

    def rows(self, positions) -> pd.MultiIndex:
        """Rows of the given decision positions, in panel order."""
        wanted = self.sessions[list(positions)]
        return self.features.index[self.features.index.get_level_values("datetime").isin(wanted)]


def make_panel(*, adverse: bool, n_sessions: int = 300, n_assets: int = 40, seed: int = 7) -> Panel:
    """Synthetic panel with a weak linear signal and overlapping 5-session labels.

    `adverse=True` adds what broke or could break a pipeline with real data:
    labels that mature late, missing features and an asset that lists late.
    """
    rng = np.random.default_rng(seed)
    weekdays = pd.bdate_range("2023-01-02", periods=n_sessions + 12)
    holidays = weekdays[[13, 40, 74, 105, 131, 178, 230]]
    sessions = weekdays.difference(holidays)[:n_sessions].rename("datetime")
    assets = [f"SYN{i:03d}" for i in range(n_assets)]
    names = [f"f{i}" for i in range(6)]

    x = rng.normal(size=(n_sessions, n_assets, len(names))) * np.array([1, 5, 0.2, 1, 3, 1]) + 0.5
    signal = x @ np.array([0.002, -0.0003, 0.004, 0.0, 0.0005, 0.0])
    daily = rng.normal(scale=0.012, size=(n_sessions, n_assets)) + signal / HORIZON
    label = np.full((n_sessions, n_assets), np.nan)
    for i in range(n_sessions - HORIZON):
        label[i] = daily[i + 1 : i + 1 + HORIZON].sum(axis=0) + signal[i]

    # Decision at 21:00 UTC; the label of session i is known at the close of i + HORIZON.
    decisions = tuple(int(t.value // 10**6) + 21 * 3_600_000 for t in sessions)
    available: list[int | None] = [
        decisions[i + HORIZON] if i + HORIZON < n_sessions else None for i in range(n_sessions)
    ]

    index = pd.MultiIndex.from_product([sessions, assets], names=["datetime", "instrument"])
    features = pd.DataFrame(x.reshape(-1, len(names)), index=index, columns=names)
    target = pd.Series(label.reshape(-1), index=index, name="ret_fwd_5")
    if adverse:
        for i in (100, 101, 102):
            available[i] = decisions[i + 60]
        features.iloc[rng.choice(len(features), 150, replace=False), 2] = np.nan
        listed = ~((index.get_level_values(1) == assets[0]) & (index.get_level_values(0) < sessions[90]))
        features, target = features[listed], target[listed]
    return Panel(features, target, sessions, decisions, tuple(available))


def make_folds(panel: Panel) -> tuple[TemporalSplit, ...]:
    return purged_splits(panel.decisions_ms, panel.label_available_ms, **SPLIT_SIZES)


def write_fold_manifest(path: Path, panel: Panel, folds) -> None:
    payload = {
        "decisions_ms": panel.decisions_ms,
        "label_available_ms": panel.label_available_ms,
        "folds": [{"train": f.train, "validation": f.validation, "test": f.test} for f in folds],
    }
    Path(path).write_text(json.dumps(payload, separators=(",", ":")), encoding="utf-8")


def read_fold_manifest(path: Path, panel: Panel) -> tuple[TemporalSplit, ...]:
    """Load folds and re-check them; a manifest is never trusted to be purged."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if tuple(raw["decisions_ms"]) != panel.decisions_ms:
        raise ValueError("fold manifest belongs to another decision clock")
    if tuple(raw["label_available_ms"]) != panel.label_available_ms:
        raise ValueError("fold manifest belongs to other label availability")
    folds = tuple(
        TemporalSplit(tuple(f["train"]), tuple(f["validation"]), tuple(f["test"])) for f in raw["folds"]
    )
    for fold in folds:
        assert_purged(panel, fold)
    return folds


def assert_purged(panel: Panel, fold: TemporalSplit) -> None:
    """Every fitting label must be known strictly before the block that follows it."""
    for fitted, following in ((fold.train, fold.validation), (fold.validation, fold.test)):
        if not fitted or not following:
            raise ValueError("fold has an empty block")
        start = panel.decisions_ms[min(following)]
        for i in fitted:
            available = panel.label_available_ms[i]
            if available is None or available >= start:
                raise ValueError(f"label of decision {i} is not mature before {start}")


def frame_hash(frame: pd.DataFrame | pd.Series) -> str:
    """Content hash that covers index, column names and exact values.

    Dates are hashed as nanoseconds: pandas 3 stores them as microseconds, and
    pandas hashes the stored integer, so the same data would get another hash.
    """
    frame = frame.to_frame() if isinstance(frame, pd.Series) else frame.copy(deep=False)
    if isinstance(frame.index, pd.MultiIndex):
        levels = [v.as_unit("ns") if isinstance(v, pd.DatetimeIndex) else v for v in frame.index.levels]
        frame.index = frame.index.set_levels(levels)
    elif isinstance(frame.index, pd.DatetimeIndex):
        frame.index = frame.index.as_unit("ns")
    digest = hashlib.sha256(repr([str(c) for c in frame.columns]).encode())
    digest.update(pd.util.hash_pandas_object(frame, index=True).to_numpy().tobytes())
    return digest.hexdigest()


def score(prediction: pd.Series, label: pd.Series) -> dict[str, float]:
    """Metrics on rows with prediction and label; missing predictions are counted, not hidden.

    IC keys are absent when no date has predictions that differ between assets.
    """
    both = pd.DataFrame({"p": prediction, "y": label.reindex(prediction.index)})
    ready = both.dropna()
    error = ready["p"] - ready["y"]
    metrics = {
        "n_scored": float(len(ready)),
        "n_not_evaluable": float(both["p"].isna().sum()),
        "mse": float((error**2).mean()),
        "mae": float(error.abs().mean()),
    }
    varied = [d for _, d in ready.groupby(level="datetime") if d["p"].nunique() > 1 and d["y"].nunique() > 1]
    if varied:
        metrics["ic"] = float(np.mean([d["p"].corr(d["y"]) for d in varied]))
        metrics["rank_ic"] = float(np.mean([d["p"].rank().corr(d["y"].rank()) for d in varied]))
    return metrics
