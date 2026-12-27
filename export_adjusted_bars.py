"""Export split-adjusted bars for the offline validators (#13, #14).

Needs the point-in-time data contract of PR #29 (``src.data.corporate_actions``)
and the Alpaca credentials in ``.env`` (never printed). Writes ``<ASSET>.csv`` for
``--csv-dir`` plus ``metadata.json``. The files are licensed data: keep them out
of Git.

Each series is adjusted once, with the splits in effect at the last bar. That
rescales past prices by a constant, so returns before a split do not change.
Dividends are not adjusted. Volume is adjusted by the same ratio.
"""
from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path

import numpy as np
import pandas as pd

from src.security import redact_secrets

ASSETS = ("ARM", "NVDA", "AMD", "AVGO", "QQQ")
COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]
ACTIONS_LIMIT = 900  # Alpaca returns at most 1000 actions per query and cuts silently
MAX_LOG_MOVE = 0.64  # same limit as src.validation.forecast_targets


def export(assets, start: str, end: str, feed: str, out: Path, timeframe: str = "1Day",
           skip_refused: bool = False) -> dict:
    from src.data.alpaca_client import download_dataset
    from src.data.corporate_actions import adjust_as_of, download_actions
    raw = {a: download_dataset(a, start, end, timeframe, feed=feed) for a in assets}
    # One query per asset: a joint query can lose splits past the limit without notice.
    parts = [download_actions([a], date.fromisoformat(start), date.fromisoformat(end)) for a in assets]
    for asset, part in zip(assets, parts):
        if len(part) >= ACTIONS_LIMIT:
            raise RuntimeError(f"{asset}: {len(part)} corporate actions, the answer may be cut")
    actions = pd.concat(parts, ignore_index=True)
    # Only splits are applied, so a repeated dividend record must not stop the export.
    # Every other action still reaches adjust_as_of, which refuses what it cannot adjust.
    actions = actions.loc[actions.type.ne("cash_dividend")]
    report, frames = {}, {}
    for asset, dataset in raw.items():
        try:
            adjusted = adjust_as_of(dataset, actions, dataset.bars.available_at.iloc[-1])
        except ValueError as error:
            if not skip_refused:
                raise
            report[asset] = {"excluded": str(error)}
            continue
        # Intraday keeps short blocks, flagged: the engine filters them itself.
        daily = timeframe == "1Day"
        bars = adjusted.bars.loc[adjusted.bars.is_complete] if daily else adjusted.bars
        largest = float(np.log(bars.close).diff().abs().max())
        if not largest <= MAX_LOG_MOVE:
            message = f"{asset}: |log return| {largest:.2f} after split adjustment"
            if not skip_refused:
                raise ValueError(message)
            report[asset] = {"excluded": message}
            continue
        splits = actions.loc[actions.symbol.eq(asset) & actions.split_ratio.notna()]
        frames[asset] = bars[COLUMNS if daily else COLUMNS + ["is_complete"]]
        report[asset] = {"bars": len(bars), "dropped_incomplete": len(adjusted.bars) - len(bars),
                         "splits": {str(s.ex_date): s.split_ratio for s in splits.itertuples()},
                         "largest_log_move": round(largest, 4), "raw_hash": dataset.meta.content_hash,
                         "meta": adjusted.meta.to_dict()}
    out.mkdir(parents=True, exist_ok=False)  # never mixes two exports
    for asset, frame in frames.items():
        frame.to_csv(out/f"{asset}.csv", index=False)
    (out/"metadata.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--feed", required=True, choices=("iex", "sip"))
    parser.add_argument("--timeframe", default="1Day", choices=("1Day", "4Hour", "1Hour"))
    parser.add_argument("--start", default="2023-09-14")
    parser.add_argument("--end", required=True, help="exclusive date, YYYY-MM-DD")
    parser.add_argument("--assets", nargs="+", default=list(ASSETS))
    parser.add_argument("--skip-refused", action="store_true",
                        help="leave out, with the reason in metadata.json, assets that cannot be adjusted")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = export(args.assets, args.start, args.end, args.feed, args.out, args.timeframe,
                        args.skip_refused)
    except Exception as error:
        raise SystemExit("FAIL: " + redact_secrets(f"{type(error).__name__}: {error}")) from None
    for asset, row in report.items():
        if "excluded" in row:
            print(asset, "EXCLUDED:", row["excluded"])
            continue
        print(asset, row["bars"], "bars; splits", row["splits"], "; max |log move|",
              row["largest_log_move"])


if __name__ == "__main__":
    main()
