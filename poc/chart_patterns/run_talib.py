"""TA-Lib candle patterns: causality, scale, speed and overlap with price-action-lib.

    python poc/chart_patterns/run_talib.py --out talib.json [--csv-dir DIR --until DATE]
"""
import argparse
import json
from pathlib import Path
import sys
import time

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).resolve().parents[2])]
import numpy as np
import pandas as pd
import talib

from adapters import EXT, _load
from synth import random_walk

CDL = talib.get_function_groups()["Pattern Recognition"]
# Hand-built candles (o, h, l, c) after a trend: TA-Lib must fire on the last bar.
DOWN = [(100-2*i, 100.3-2*i, 97.7-2*i, 98-2*i) for i in range(14)]
UP = [(70+2*i, 72.3+2*i, 69.7+2*i, 72+2*i) for i in range(14)]
# Same trends ending in a long candle, which the two- and three-bar figures need.
DOWN_L, UP_L = DOWN[:-1]+[(75.5, 75.7, 71.8, 72.0)], UP[:-1]+[(94.5, 98.2, 94.3, 98.0)]
CANON = {
    "CDLENGULFING": [(DOWN+[(71.5, 74.8, 71.3, 74.5)], 1), (UP+[(98.5, 98.7, 95.2, 95.5)], -1)],
    "CDLHAMMER": [(DOWN+[(71.0, 71.55, 67.5, 71.5)], 1)],
    "CDLSHOOTINGSTAR": [(UP+[(98.6, 102.0, 98.55, 99.0)], -1)],
    "CDLMORNINGSTAR": [(DOWN_L+[(71.0, 71.4, 70.6, 71.2), (71.8, 74.4, 71.7, 74.2)], 1)],
    "CDLEVENINGSTAR": [(UP_L+[(99.0, 99.4, 98.6, 98.8), (98.2, 98.3, 95.6, 95.8)], -1)],
    "CDLPIERCING": [(DOWN_L+[(71.0, 74.7, 70.9, 74.5)], 1)],
    "CDLDARKCLOUDCOVER": [(UP_L+[(99.0, 99.1, 95.3, 95.5)], -1)],
    "CDLDOJI": [(DOWN+[(72.0, 72.9, 71.1, 72.02)], 1)],
    "CDL3WHITESOLDIERS": [(DOWN+[(72.2, 74.25, 72.1, 74.2), (73.2, 75.45, 73.1, 75.4), (74.4, 76.65, 74.3, 76.6)], 1)],
    "CDLHARAMI": [(DOWN_L+[(72.6, 73.2, 72.4, 73.0)], 1)],
}
PAIRS = {"CDLENGULFING": ("detect_engulfing_bullish", "detect_engulfing_bearish"),
         "CDLHAMMER": ("detect_hammer",), "CDLSHOOTINGSTAR": ("detect_shooting_star",),
         "CDLMORNINGSTAR": ("detect_morning_star",), "CDLEVENINGSTAR": ("detect_evening_star",),
         "CDLPIERCING": ("detect_piercing_pattern",), "CDLDARKCLOUDCOVER": ("detect_dark_cloud_cover",),
         "CDLDOJI": ("detect_doji",), "CDLHARAMI": ("detect_harami_bullish", "detect_harami_bearish"),
         "CDL3WHITESOLDIERS": ("detect_three_white_soldiers",)}


def cdl(name, frame):
    return getattr(talib, name)(*(np.asarray(frame[c], dtype=float) for c in ("open", "high", "low", "close")))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--csv-dir")
    ap.add_argument("--until", default="2026-09-18")
    a = ap.parse_args()
    if a.csv_dir:
        series = {}
        for path in sorted(Path(a.csv_dir).glob("*.csv")):
            bars = pd.read_csv(path)
            stamp = pd.to_datetime(bars.timestamp, utc=True)
            series[path.stem] = bars.loc[stamp < pd.Timestamp(a.until, tz="UTC")+pd.Timedelta(days=1)].reset_index(drop=True)
    else:
        rng = np.random.default_rng(3)
        series = {f"synthetic{i}": random_walk(rng, 1000).bars for i in range(4)}
    out = {"talib": talib.__version__, "functions": len(CDL), "series": len(series),
           "bars": sum(map(len, series.values()))}

    canon = {}
    for name, examples in CANON.items():
        for k, (rows, sign) in enumerate(examples):
            frame = pd.DataFrame(rows, columns=["open", "high", "low", "close"])
            canon[f"{name}{'+' if sign > 0 else '-'}"] = bool(np.sign(cdl(name, frame)[-1]) == sign)
    out["canonical_examples_detected"] = f"{sum(canon.values())}/{len(canon)}"
    out["canonical_missed"] = [k for k, v in canon.items() if not v]

    start = time.perf_counter()
    values = {t: {n: cdl(n, b) for n in CDL} for t, b in series.items()}
    out["ms_per_1000_bars_all_61"] = round(1e6*(time.perf_counter()-start)/out["bars"], 2)

    # Prefix: the last value of each prefix must equal the value in the full run.
    bad, checks = set(), 0
    for t, b in list(series.items())[:6]:
        for cut in range(60, len(b), max(1, len(b)//150)):
            part = b.iloc[:cut+1]
            for n in CDL:
                checks += 1
                if not np.array_equal(cdl(n, part), values[t][n][:cut+1]):
                    bad.add(n)
    out["prefix_checks"], out["prefix_failures"] = checks, sorted(bad)
    changed = set()
    for t, b in list(series.items())[:6]:
        scaled = b[["open", "high", "low", "close"]]*8.       # power of two: no rounding noise
        changed |= {n for n in CDL if not np.array_equal(cdl(n, scaled), values[t][n])}
    out["scale_failures"] = sorted(changed)
    out["share_of_bars_with_label"] = round(float(np.mean(np.concatenate(
        [np.any([v != 0 for v in s.values()], axis=0) for s in values.values()]))), 3)
    counts = {n: int(sum((values[t][n] != 0).sum() for t in series)) for n in CDL}
    out["never_seen"] = [n for n, c in counts.items() if c == 0]
    out["per_1000_bars"] = {n: round(1000*c/out["bars"], 1) for n, c in sorted(counts.items(), key=lambda x: -x[1])[:12]}

    if (EXT/"pal").exists():
        lib = _load("pal", "price_action_lib.patterns.candlestick").CandlestickPatterns()
        agree, seconds = {}, 0.
        for n, methods in PAIRS.items():
            both = either = ours = theirs = 0
            for t, b in list(series.items())[:6]:
                frame = b[["open", "high", "low", "close", "volume"]].astype(float)
                start = time.perf_counter()
                other = np.array([np.asarray(getattr(lib, m)(frame.copy()).fillna(False)).astype(str)
                                for m in methods])
                other = ~np.isin(other, ("False", "")).all(axis=0)
                seconds += time.perf_counter()-start
                mine = values[t][n] != 0
                both += int((mine & other).sum()); either += int((mine | other).sum())
                ours += int(mine.sum()); theirs += int(other.sum())
            agree[n] = {"talib": ours, "price_action_lib": theirs, "jaccard": round(both/max(1, either), 2)}
        out["overlap_with_price_action_lib"] = agree
        out["price_action_lib_ms_per_1000_bars_10_patterns"] = round(
            1e6*seconds/sum(len(b) for b in list(series.values())[:6]), 1)
    Path(a.out).write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
