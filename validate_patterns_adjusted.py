"""Run ``validate_patterns.py`` unchanged on split-adjusted bars from disk (#13).

``--data`` holds one folder per timeframe (``1Day``, ``4Hour``, ``1Hour``) written
by ``export_adjusted_bars.py``. Only the bar download is replaced: engine, cuts,
external context and checks are those of ``validate_patterns.py``. A missing
file stops the run; nothing falls back to unadjusted prices.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from dotenv import load_dotenv
import pandas as pd

import src.data.alpaca_client as client
import validate_patterns


def reader(folder: Path):
    def bars_from_disk(symbol, start, end, timeframe="1Day", session="regular", feed=None):
        frame = pd.read_csv(folder/timeframe/f"{symbol}.csv")
        frame["timestamp"] = pd.to_datetime(frame.timestamp, utc=True)
        first, last = client._bounds(start, end)
        inside = frame.timestamp.ge(first) & frame.timestamp.lt(last)
        if not inside.any():
            raise ValueError(f"{symbol} {timeframe}: no bars in the requested window")
        return frame.loc[inside].reset_index(drop=True)
    return bars_from_disk


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--label", required=True, help="feed and adjustment, for the report")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    # The replaced download is what used to load the keys: without this, macro data
    # silently falls back to FRED's current revisions, which the engine excludes.
    load_dotenv(Path(__file__).resolve().parent/".env")
    client.download_historical_bars = reader(args.data)
    client.data_feed = lambda value=None: args.label
    args.out.mkdir(parents=True, exist_ok=False)
    validate_patterns.OUT = args.out
    validate_patterns.LOG = args.out/"validation.log"
    sys.argv = ["validate_patterns.py", "--debug-prefix"]
    validate_patterns.main()


if __name__ == "__main__":
    main()
