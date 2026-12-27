"""Trendlines: pytrendline, trendln and neurotrader888 against Quant's swings.

    python poc/chart_patterns/run_trendlines.py --out lines.json
Each method sees only the 90 bars ending at the last pivot-confirmed bar before
the break of a synthetic figure and must return the resistance and the support
at that bar. Truth: the two lines through the anchors that built the figure.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys
import time

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).resolve().parents[2])]
import numpy as np

from adapters import _load
from src.structure.swings import atr, atr_reversal_swings
from synth import TEMPLATES, shaped

KINDS = ("tri_asc", "tri_desc", "tri_sym", "wedge_rise", "wedge_fall", "rectangle")
LOOK = 90


def quant_fit(w):
    """OLS through the last three confirmed zigzag pivots of each side."""
    sw = atr_reversal_swings(w, 1.5)
    out = []
    for kind in ("swing_high", "swing_low"):
        p = sw.loc[sw.type.eq(kind)].tail(3)
        out.append(None if len(p) < 2 else tuple(np.polyfit(p.bar_index, p.price_level, 1)))
    return out


def neuro_fit(w):
    lib = _load("neuro-ta", "trendline_automation")
    low, high = lib.fit_trendlines_high_low(w.high.to_numpy(), w.low.to_numpy(), w.close.to_numpy())
    return [high, low]


def pytrend_fit(w):
    lib = _load("pytrendline", "pytrendline.detect")
    structs = _load("pytrendline", "pytrendline.structs")
    frame = w[["open", "high", "low", "close"]].rename(columns=str.capitalize).assign(Date=w.timestamp)
    candles = structs.CandlestickData(frame, "1d", datetime_col="Date")
    res = lib.detect(candles, structs.TrendlineTypes.BOTH, all_pts_must_be_pivots=True)
    out = []
    for side in ("resistance_trendlines", "support_trendlines"):
        t = res[side]
        out.append(None if t is None or not len(t) else (float(t.iloc[0].m), float(t.iloc[0].b)))
    return out


def trendln_fit(w):
    lib = _load("trendln", "trendln")
    (_, _, lows, _), (_, _, highs, _) = lib.calc_support_resistance(
        (w.low.tolist(), w.high.tolist()), window=len(w))
    return [None if not t else tuple(t[0][1][:2]) for t in (highs, lows)]


METHODS = {"swings de Quant + ajuste": quant_fit, "neurotrader888": neuro_fit,
           "pytrendline": pytrend_fit, "trendln": trendln_fit}


def truth(case):
    """Lines through first and last same-side anchors, from the generated bars."""
    spec = TEMPLATES[case.kind]
    y = [a[1] for a in spec["a"]]
    pos = case.anchors
    tops = [j for j in range(1, len(y)) if y[j] > y[j-1]]
    lows = [j for j in range(1, len(y)) if y[j] < y[j-1]]
    out = []
    for side, col in ((tops, "high"), (lows, "low")):
        v = case.bars[col].to_numpy()
        out.append(tuple(np.polyfit([pos[j] for j in side], [v[pos[j]] for j in side], 1)))
    return out


def one(case):
    at = case.brk-1
    w = case.bars.iloc[max(case.start+3, at-LOOK+1):at+1].reset_index(drop=True)
    offset, unit = at-len(w)+1, float(atr(case.bars).iloc[at])
    real, rows = truth(case), {}
    for name, fn in METHODS.items():
        start = time.perf_counter()
        try:
            lines, failed = fn(w), 0
        except Exception:
            lines, failed = [None, None], 1
        seconds = time.perf_counter()-start
        err = [None if l is None else abs(l[0]*(at-offset)+l[1]-(r[0]*at+r[1]))/unit for l, r in zip(lines, real)]
        slope = [None if l is None else abs(l[0]-r[0])*20/unit for l, r in zip(lines, real)]
        rows[name] = dict(err=err, slope=slope, seconds=seconds, failed=failed, bars=len(w))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--per-pattern", type=int, default=12)
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()
    rng = np.random.default_rng(99)
    cases = [shaped(k, rng) for k in KINDS for _ in range(a.per_pattern)]
    with ProcessPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(one, cases))
    out = {"figures": len(cases), "sides": 2*len(cases), "methods": {}}
    for name in METHODS:
        err = [e for r in rows for e in r[name]["err"]]
        got = [e for e in err if e is not None]
        slope = [e for r in rows for e in r[name]["slope"] if e is not None]
        out["methods"][name] = {
            "line_found": round(len(got)/len(err), 2),
            "within_half_atr": round(sum(e <= .5 for e in got)/len(err), 2),
            "median_error_atr": round(float(np.median(got)), 2) if got else None,
            "median_slope_error_atr_per_20_bars": round(float(np.median(slope)), 2) if slope else None,
            "failures": sum(r[name]["failed"] for r in rows),
            "median_ms": round(1000*float(np.median([r[name]["seconds"] for r in rows])), 1),
            "window_bars_median": float(np.median([r[name]["bars"] for r in rows]))}
    Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
