"""Decision snapshots, future labels and fold manifests (issue #16, AC-04).

Snapshots hold only what was known at one decision; labels live in another
table, keyed by ``snapshot_id``. ``episode_table`` stays a retrospective report:
its score_max, final state and final evidence must never be used as features.

``decision_at`` is when the bar was available, supplied by the caller and never
assumed equal to the bar close (issue #11 defines it for real data).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.patterns.base import PatternResult

from .data_freeze import digest, encoded
from .point_in_time_splits import TemporalSplit, purged_splits

HASHES = ("data_id", "code_id", "config_id")
SCORES = ("score", "score_structure", "score_volatility", "score_regime", "score_context",
          "score_momentum")
SNAPSHOT_COLUMNS = ["snapshot_id", "ticker", "timeframe", "pattern", "pattern_family", "direction",
                    "kind", "episode_id", "bar_index", "bar_timestamp", "decision_at", "state",
                    *SCORES, "evidence_for", "evidence_against", "regime", "volatility", "notes",
                    *HASHES]
MANIFEST_SCHEMA = "quant.folds/1"


def _available(available_at: pd.Series, bars: pd.Index) -> pd.Series:
    """Availability per bar timestamp; fails closed on anything unknown."""
    if not isinstance(available_at.dtype, pd.DatetimeTZDtype) or not available_at.index.is_unique:
        raise ValueError("available_at needs unique bar timestamps and time-zone aware values")
    found = available_at.reindex(bars)
    if found.isna().any():
        raise ValueError(f"unknown availability for {int(found.isna().sum())} bars")
    if (found.to_numpy() < bars.to_numpy()).any():
        raise ValueError("a bar cannot be available before its own timestamp")
    return found


def decision_snapshots(results: list[PatternResult], available_at: pd.Series,
                       identity: dict[str, str]) -> pd.DataFrame:
    """One row when an episode is detected and another when it is confirmed.

    Each row is copied from the result of that same bar. ``identity`` carries
    the data, code and configuration identifiers and is part of the row id.
    """
    if set(identity) != set(HASHES) or not all(identity.values()):
        raise ValueError(f"identity needs {HASHES}")
    rows, seen = [], set()
    for r in sorted(results, key=lambda r: (r.pattern_name, r.bar_index)):
        if r.episode_id is None:
            continue
        kinds = []
        if r.first_detected_at == r.timestamp:
            kinds.append("detected")
        if r.confirmed_at is not None and r.confirmed_at == r.timestamp:
            kinds.append("confirmed")
        for kind in kinds:
            key = (r.ticker, r.timeframe, r.pattern_name, r.episode_id, kind)
            if key in seen:
                raise ValueError(f"duplicate snapshot: {key}")
            seen.add(key)
            rows.append({"ticker": r.ticker, "timeframe": r.timeframe, "pattern": r.pattern_name,
                         "pattern_family": r.pattern_family, "direction": r.direction, "kind": kind,
                         "episode_id": r.episode_id, "bar_index": r.bar_index,
                         "bar_timestamp": r.timestamp, "state": r.state,
                         **{name: getattr(r, name) for name in SCORES},
                         "evidence_for": ";".join(r.evidence_for),
                         "evidence_against": ";".join(r.evidence_against),
                         "regime": r.regime_context.get("label"),
                         "volatility": r.volatility_context.get("label"),
                         "notes": ";".join(r.notes), **identity})
    if not rows:
        return pd.DataFrame(columns=SNAPSHOT_COLUMNS)
    out = pd.DataFrame(rows)
    out["decision_at"] = _available(available_at, pd.Index(out.bar_timestamp)).to_numpy()
    out["decision_at"] = pd.to_datetime(out.decision_at, utc=True)
    out["snapshot_id"] = [digest(encoded({**row, "bar_timestamp": when.isoformat(),
                                          "decision_at": at.isoformat()}))[:32]
                          for row, when, at in zip(rows, out.bar_timestamp, out.decision_at)]
    return out[SNAPSHOT_COLUMNS].sort_values(["decision_at", "pattern", "kind"], ignore_index=True)


def snapshot_labels(snapshots: pd.DataFrame, bars: pd.DataFrame, available_at: pd.Series,
                    horizon: int, as_of: pd.Timestamp) -> pd.DataFrame:
    """Future log return and variance over ``horizon`` whole bars after the decision.

    ``bars`` holds ``open`` and ``close`` of one ticker and timeframe, indexed by
    bar start. The label runs from the open of the first bar that starts strictly
    after ``decision_at``, so no price printed before the decision enters it. The
    gap up to that open is left out: this is a statistical label, not a fill
    price. A label is ``mature`` only when its last bar was available strictly
    before ``as_of``; otherwise it is ``immature`` and carries no partial value.
    """
    if horizon < 1:
        raise ValueError("horizon must be >= 1")
    if snapshots[["ticker", "timeframe"]].drop_duplicates().shape[0] > 1:
        raise ValueError("label one ticker and timeframe at a time")
    if not bars.index.is_monotonic_increasing or not bars.index.is_unique:
        raise ValueError("bars need a sorted unique index")
    known = _available(available_at, bars.index)
    opens, closes = (np.log(bars[c].to_numpy(dtype=float)) for c in ("open", "close"))
    rows = []
    for snap in snapshots.itertuples():
        first = bars.index.searchsorted(snap.decision_at, side="right")
        end = first + horizon
        when = known.iloc[first:end].max() if end <= len(bars) else pd.NaT
        row = {"snapshot_id": snap.snapshot_id, "horizon": horizon, "decision_at": snap.decision_at,
               "label_start": bars.index[first] if first < len(bars) else pd.NaT,
               "label_available_at": when, "status": "immature", "log_return": np.nan,
               "variance": np.nan}
        if when is not pd.NaT and when < as_of:
            steps = np.diff(np.r_[opens[first], closes[first:end]])
            row |= {"status": "mature", "log_return": float(steps.sum()),
                    "variance": float(steps @ steps)}
        rows.append(row)
    out = pd.DataFrame(rows, columns=["snapshot_id", "horizon", "decision_at", "label_start",
                                      "label_available_at", "status", "log_return", "variance"])
    for name in ("label_start", "label_available_at"):
        out[name] = pd.to_datetime(out[name], utc=True)
    return out


def decision_clock(labels: pd.DataFrame) -> tuple[list[int], list[int | None]]:
    """Common clock of the whole universe in UTC milliseconds.

    All samples deciding at the same instant share one entry, available when
    the last of their labels is. One immature label makes the entry immature.
    """
    decisions, available = [], []
    for when, group in labels.groupby("decision_at", sort=True):
        decisions.append(int(when.timestamp()*1000))
        mature = group.status.eq("mature").all()
        # Round up: a label must never look available earlier than it was.
        available.append(int(np.ceil(group.label_available_at.max().timestamp()*1000))
                         if mature else None)
    return decisions, available


def fold_manifest(decisions: list[int], available: list[int | None], identity: dict[str, str], *,
                  train_size: int, validation_size: int, test_size: int,
                  expanding: bool = False) -> dict:
    """Purged folds plus the boundaries needed to audit them without this code."""
    splits = purged_splits(decisions, available, train_size=train_size,
                           validation_size=validation_size, test_size=test_size,
                           expanding=expanding)
    folds = []
    for split in splits:
        folds.append({"train": list(split.train), "validation": list(split.validation),
                      "test": list(split.test),
                      "train_label_max_ms": max(available[i] for i in split.train),
                      "validation_start_ms": decisions[split.validation[0]],
                      "validation_label_max_ms": max(available[i] for i in split.validation),
                      "test_start_ms": decisions[split.test[0]],
                      "purged": split.test[0] - len(split.validation) - len(split.train)
                      if expanding else None})
    manifest = {"schema": MANIFEST_SCHEMA, "identity": dict(identity),
                "rule": "label_available_ms < first decision of the next segment",
                "config": {"train_size": train_size, "validation_size": validation_size,
                           "test_size": test_size, "expanding": expanding},
                "decisions_ms": list(decisions), "label_available_ms": list(available),
                "folds": folds}
    manifest["manifest_id"] = digest(encoded(manifest))
    verify_folds(manifest)
    return manifest


def verify_folds(manifest: dict) -> None:
    """Independent leakage check over the stored indices, not over the splitter.

    Same invariant as ``assert_no_split_leakage`` in TalyxTerminal (generators.py,
    d24906df), with a strict comparison and immature labels rejected.
    """
    body = {k: v for k, v in manifest.items() if k != "manifest_id"}
    if manifest.get("manifest_id") != digest(encoded(body)):
        raise ValueError("fold manifest changed after it was written")
    d, a = manifest["decisions_ms"], manifest["label_available_ms"]
    if len(d) != len(a) or any(x >= y for x, y in zip(d, d[1:])):
        raise ValueError("invalid decision clock")
    tested: set[int] = set()
    for k, fold in enumerate(manifest["folds"]):
        split = TemporalSplit(*(tuple(fold[s]) for s in ("train", "validation", "test")))
        if not split.train or not split.validation or not split.test:
            raise ValueError(f"fold {k}: empty segment")
        for name, part, following in (("train", split.train, split.validation),
                                      ("validation", split.validation, split.test)):
            limit = min(d[i] for i in following)
            if any(a[i] is None or a[i] >= limit for i in part) or max(d[i] for i in part) >= limit:
                raise ValueError(f"fold {k}: leakage from {name} into the next segment")
        if tested & set(split.test):
            raise ValueError(f"fold {k}: test decisions used twice")
        tested |= set(split.test)
