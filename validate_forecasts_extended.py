"""Protocol AC-06/2: volatility and return forecasts on more assets and years (#14).

Rules, universe and periods below were fixed and published before any forecast
was computed. ``--csv-dir`` needs the folder written by ``export_adjusted_bars.py
--skip-refused`` with ``--end 2026-09-19``, so sealed labels are not even on disk;
a later bar stops the run. ``--synthetic`` runs offline on simulated series.

No model status is changed: ``decisions.csv`` only lists candidates for review.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import json
from pathlib import Path
import time
import traceback

import pandas as pd

from src.security import redact_secrets
from src.validation.data_freeze import digest, encoded, frame_bytes
from src.validation.forecast_evaluation import (ForecastConfig, add_losses, forecast_records,
                                                paired_comparison, score_table)
from src.validation.forecast_models import ABSURD_HIGH, ABSURD_LOW, EWMA_LAMBDA, HAR_BARS, \
    PERSISTENCE_BARS
from src.validation.forecast_targets import check_adjusted
from validate_regime_reproducibility import common_dates, git_commit, load_csv, synthetic_bars, versions

PROTOCOL = "AC-06/2"
# Large and liquid today, picked before any forecast: survivorship bias is declared.
UNIVERSE = ("SPY", "QQQ", "IWM", "DIA", "XLE", "XLV", "TLT", "GLD",
            "NVDA", "AMD", "AVGO", "AAPL", "MSFT", "AMZN", "META", "GOOGL", "TSLA", "CSCO", "INTC",
            "TXN", "QCOM", "ORCL", "ADBE", "JPM", "BAC", "V", "XOM", "CVX", "UNH", "PG", "KO", "WMT",
            "COST", "HD")
CALENDAR = "SPY"
START, SEALED_AFTER = "2016-01-04", "2026-09-18"
MIN_COVERAGE, MIN_ASSETS = 0.99, 20
# Forecasts on dates from RECENT on were already scored in Phase 4.1 or AC-06/1.
RECENT = "2023-09-14"
CONFIG = ForecastConfig(min_train=504, step=5, confidence=0.99, evaluation_end=SEALED_AFTER, robust=True)
FAMILIES = {  # one Holm family each, in each period
    "variance_vs_ewma": ("variance", "EWMA", "qlike", ("HAR", "GARCH", "GJR-GARCH", "EGARCH")),
    "ewma_vs_persistence": ("variance", "persistence", "qlike", ("EWMA",)),
    "return_vs_zero": ("return", "zero", "se", ("hist_mean", "AutoReg", "kalman_level", "kalman_trend"))}
MAX_FALLBACK, MIN_ASSET_SHARE = 0.01, 2/3
MAX_SKEWNESS = 3.0  # above it the test rejects too often: an indication at most
STRESS = ("2020-02-01", "2020-06-30")  # reported without these months; never decides


def select(data: dict[str, pd.DataFrame]) -> tuple[dict[str, pd.DataFrame], dict[str, str]]:
    """Assets with enough history, by a rule that looks at dates only."""
    days = {a: set(f.timestamp) for a, f in data.items()}
    reference = days[CALENDAR]
    excluded = {a: f"coverage {len(d & reference)/len(reference):.3f}" for a, d in days.items()
                if len(d & reference) < MIN_COVERAGE*len(reference)}
    kept = {a: d & reference for a, d in days.items() if a not in excluded}
    # Different gaps add up in the intersection: drop the asset with most missing
    # sessions (the last one listed on a tie) until the common dates are enough.
    while len(set.intersection(*kept.values())) < MIN_COVERAGE*len(reference):
        worst = min(reversed(list(kept)), key=lambda a: len(kept[a]))
        excluded[worst] = f"common dates below {MIN_COVERAGE:.0%}; coverage {len(kept.pop(worst))/len(reference):.3f}"
    return {a: data[a] for a in kept}, excluded


def compare(losses: pd.DataFrame, cfg: ForecastConfig) -> pd.DataFrame:
    """Every family in each period. A label crossing RECENT belongs to neither side.

    A significant result on a strongly skewed series reads ``skewed_indication``.
    """
    recent = pd.Timestamp(RECENT, tz=losses.origin.dt.tz)
    periods = {"unseen": losses.loc[losses.label_end < recent], "recent": losses.loc[losses.origin >= recent]}
    first, last = (pd.Timestamp(day, tz=losses.origin.dt.tz) for day in STRESS)
    calm = periods["unseen"]
    periods["unseen_without_stress"] = calm.loc[(calm.label_end < first) |
                                                (calm.origin >= last + pd.Timedelta(days=1))]
    parts = []
    for period, frame in periods.items():
        for family, (target, reference, loss, models) in FAMILIES.items():
            part = frame.loc[frame.model.isin((*models, reference))]
            if part.loc[part.target.eq(target)].empty:
                continue
            result = paired_comparison(part, cfg, target, reference, loss)
            skewed = result.reading.isin(["lower_loss", "higher_loss"]) & result.skewness.abs().gt(MAX_SKEWNESS)
            result["reading"] = result.reading.mask(skewed, "skewed_indication")
            parts.append(result.assign(period=period, family=family))
    return pd.concat(parts, ignore_index=True)


def decide(tests: pd.DataFrame, losses: pd.DataFrame) -> pd.DataFrame:
    """The four pre-set conditions, per model and horizon, on the unseen period."""
    keys = ["family", "target", "horizon", "model"]
    pooled = tests.loc[tests.scope.eq("ALL")].set_index(["period", *keys])
    assets = tests.loc[tests.scope.ne("ALL") & tests.period.eq("unseen")]
    favourable = assets.assign(better=assets.mean_diff.lt(0)).groupby(keys).better.mean()
    old = losses.loc[losses.label_end < pd.Timestamp(RECENT, tz=losses.origin.dt.tz)]
    unusable = old.status.isin(["fallback", "fit_failed"])
    failed = old.assign(bad=unusable).groupby(["target", "horizon", "model"]).bad.mean()
    rows = []
    for key, row in pooled.loc["unseen"].iterrows():
        later = pooled.mean_diff.get(("recent", *key), float("nan"))
        out = dict(zip(keys, key)) | {
            "mean_diff": row.mean_diff, "p_holm": row.p_holm, "skewness": row.skewness,
            "reading": row.reading,
            "mean_diff_without_stress": pooled.mean_diff.get(("unseen_without_stress", *key), float("nan")),
            "recent_mean_diff": later, "assets_better": favourable.get(key, float("nan")),
            "fallback_share": failed.get(key[1:], float("nan")),
            "reference_fallback_share": failed.get((*key[1:3], row.reference), float("nan"))}
        out["candidate"] = bool(row.reading == "lower_loss" and later < 0
                                and out["assets_better"] >= MIN_ASSET_SHARE
                                and out["fallback_share"] <= MAX_FALLBACK)
        rows.append(out)
    return pd.DataFrame(rows)


def protocol(cfg: ForecastConfig, data: dict[str, pd.DataFrame], excluded: dict, meta: dict) -> dict:
    body = {"protocol": PROTOCOL, "config": cfg.as_dict(), "universe": UNIVERSE, "excluded": excluded,
            "data": meta, "families": FAMILIES, "recent_from": RECENT,
            "fixed": {"ewma_lambda": EWMA_LAMBDA, "persistence_bars": PERSISTENCE_BARS,
                      "har_bars": HAR_BARS, "absurd_band": [ABSURD_LOW, ABSURD_HIGH], "blas_threads": 1},
            "max_skewness": MAX_SKEWNESS, "stress_months": STRESS, "min_coverage": MIN_COVERAGE,
            "candidate_rule": {"reading": "lower_loss", "recent_mean_diff": "<0",
                               "min_asset_share": MIN_ASSET_SHARE, "max_fallback": MAX_FALLBACK},
            "assets": {a: {"rows": len(f), "first": str(f.timestamp.iloc[0]),
                           "last": str(f.timestamp.iloc[-1]), "sha256": digest(frame_bytes(f))}
                       for a, f in data.items()},
            "git_commit": git_commit(),
            "versions": {**versions(), "arch": __import__("arch").__version__}}
    return {**body, "protocol_id": digest(encoded(body))}


def run(data: dict[str, pd.DataFrame], excluded: dict, cfg: ForecastConfig, out: Path, meta: dict,
        jobs: int = 1, min_assets: int = MIN_ASSETS) -> pd.DataFrame:
    started = time.perf_counter()
    if CALENDAR in data:
        data, short = select(data)
        excluded = {**excluded, **short}
    if len(data) < min_assets:
        raise ValueError(f"only {len(data)} usable assets, {min_assets} required")
    data = common_dates(data)
    check_adjusted(data)
    if cfg.evaluation_end:
        for asset, frame in data.items():
            limit = pd.Timestamp(cfg.evaluation_end, tz="UTC") + pd.Timedelta(days=1)
            if frame.timestamp.iloc[-1] >= limit:
                raise ValueError(f"{asset}: sealed bars after {cfg.evaluation_end} are in the input")
    out.mkdir(parents=True, exist_ok=False)  # one run per folder: never overwrites a result
    plan = protocol(cfg, data, excluded, meta)
    (out/"protocol.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
    closes = [f.set_index("timestamp").close for f in data.values()]
    if jobs > 1:
        with ProcessPoolExecutor(min(jobs, len(data))) as pool:
            records = list(pool.map(forecast_records, data, closes, [cfg]*len(data)))
    else:
        records = [forecast_records(a, c, cfg) for a, c in zip(data, closes)]
    losses = add_losses(pd.concat(records, ignore_index=True))
    tests = compare(losses, cfg)
    decisions = decide(tests, losses)
    status = losses.groupby(["asset", "target", "horizon", "model", "status"]).size().rename("rows")
    scored = losses.loc[~(losses.model.eq("EGARCH") & losses.horizon.gt(1))]
    for name, frame in (("forecasts", losses), ("comparisons", tests), ("decisions", decisions),
                        ("fit_status", status.reset_index()), ("scores", score_table(scored))):
        frame.to_csv(out/f"{name}.csv", index=False)
    (out/"run_metadata.json").write_text(json.dumps(
        {"generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
         "protocol_id": plan["protocol_id"], "seconds": round(time.perf_counter()-started, 1)},
        indent=2), encoding="utf-8")
    return decisions


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--synthetic", action="store_true", help="offline run on simulated series")
    source.add_argument("--csv-dir", type=Path, help="folder written by export_adjusted_bars.py")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.synthetic:
            data = synthetic_bars(2100, ["A", "B", "C"])
            for frame in data.values():  # 2016 to early 2024, crossing RECENT
                frame["timestamp"] = pd.bdate_range("2016-01-04", periods=len(frame), tz="UTC")
            decisions = run(data, {}, CONFIG, args.out, {"source": "synthetic"}, args.jobs, 3)
        else:
            exported = json.loads((args.csv_dir/"metadata.json").read_text(encoding="utf-8"))
            if set(exported) != set(UNIVERSE):
                raise ValueError("the export does not cover exactly the protocol universe")
            excluded = {a: row["excluded"] for a, row in exported.items() if "excluded" in row}
            data, meta = load_csv(args.csv_dir, [a for a in UNIVERSE if a not in excluded])
            if CALENDAR not in data:
                raise ValueError(f"{CALENDAR} is required")
            decisions = run(data, excluded, CONFIG, args.out, meta, args.jobs)
    except Exception:
        print("FAIL: " + redact_secrets(traceback.format_exc()))
        raise SystemExit(1) from None
    print(decisions.to_string(index=False))
    print(f"DONE: outputs in {args.out}")


if __name__ == "__main__":
    main()
