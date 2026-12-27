"""Detectors on real daily bars: causality, frequency, agreement. No outcomes.

    python poc/chart_patterns/run_real.py --csv-dir DIR --out real.json

There is no ground truth here, so no precision or recall is reported. Instead
each count is compared with surrogates: the same candles in random order, which
keep the return distribution and destroy any figure. That ratio is descriptive
only: run_control.py shows it can fall below 1 on series full of figures. Nothing is measured after
a detection. By default only 12 assets and 2016-2019 are read, so later data
stay clean for a real usefulness test. Only aggregates are written.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import signal
import sys
import time

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).resolve().parents[2])]
import numpy as np
import pandas as pd

from adapters import DETECTORS, REPLAY
from evaluate import detect, episodes, iou

FAST = ["neurotrader888", "prototipo Quant (candidato)", "prototipo Quant (confirmado)"]
SLOW = ["price-action-lib", "crypto-chart-patterns", "stock-pattern"]
WINDOW = 200


def shuffled(bars, rng):
    """Same candles (gap and intraday shape), random order."""
    prev = bars.close.shift().to_numpy()
    rel = {c: np.log(bars[c].to_numpy()/prev)[1:] for c in ("open", "high", "low", "close")}
    order = rng.permutation(len(bars)-1)
    base = np.r_[0, np.cumsum(rel["close"][order])]
    out = bars.copy()
    for c in rel:
        out[c] = np.r_[bars[c].iloc[0]/bars.close.iloc[0], np.exp(base[:-1]+rel[c][order])]*bars.close.iloc[0]
    out["volume"] = np.r_[bars.volume.iloc[0], bars.volume.to_numpy()[1:][order]]
    return out


def task(args):
    name, ticker, bars, seed = args
    start = time.perf_counter()
    causal, _, gone, seen = detect(name, bars)
    seconds = time.perf_counter()-start
    broken = checks = 0
    if name not in REPLAY and seed is None:
        for cut in range(100, len(bars)-1, max(1, len(bars)//12)):
            part = DETECTORS[name](bars.iloc[:cut+1].reset_index(drop=True))
            checks += 1
            broken += sorted(d for d in part if d[3] <= cut) != sorted(
                d for d in DETECTORS[name](bars) if d[3] <= cut) if name != "stock-pattern" else 0
    return name, ticker, seed, [tuple(e) for e in episodes(causal)], gone, seen, broken, checks, seconds, len(bars), \
        [d[3]-d[2] for d in causal]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv-dir", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--start", default="2016-01-01")
    ap.add_argument("--until", default="2019-12-31")
    ap.add_argument("--assets", type=int, default=12)
    ap.add_argument("--jobs", type=int, default=2)
    a = ap.parse_args()
    if pd.Timestamp(a.until) > pd.Timestamp("2026-09-18"):
        raise SystemExit("bars after 2026-09-18 are sealed")
    series = {}
    for path in sorted(Path(a.csv_dir).glob("*.csv"))[:a.assets]:
        bars = pd.read_csv(path)
        bars["timestamp"] = pd.to_datetime(bars.timestamp, utc=True)
        keep = bars.timestamp.between(pd.Timestamp(a.start, tz="UTC"),
                                      pd.Timestamp(a.until, tz="UTC")+pd.Timedelta(days=1))
        series[path.stem] = bars.loc[keep, ["timestamp", "open", "high", "low", "close", "volume"]].astype(
            {c: float for c in ("open", "high", "low", "close", "volume")}).reset_index(drop=True)
    jobs = []
    # stock-pattern needs a POSIX timer to survive its endless loops.
    slow = [n for n in SLOW if n != "stock-pattern" or hasattr(signal, "setitimer")]
    for i, (t, b) in enumerate(series.items()):
        rng = np.random.default_rng(1000+i)
        fakes = [shuffled(b, rng) for _ in range(3)]
        for name in FAST:
            jobs += [(name, t, b, None)]+[(name, t, f, k) for k, f in enumerate(fakes)]
        # Quadratic or per-prefix libraries: one 200-bar window, real and shuffled.
        for name in slow:
            jobs += [(name, t, b.iloc[-WINDOW:].reset_index(drop=True), None),
                     (name, t, fakes[0].iloc[-WINDOW:].reset_index(drop=True), 0)]
    with ProcessPoolExecutor(a.jobs) as pool:
        rows = list(pool.map(task, jobs))
    out = {"assets": list(series), "from": a.start, "until": a.until,
           "bars": sum(map(len, series.values())), "slow_window_bars": WINDOW, "detectors": {}}
    for name in FAST+slow:
        real = [r for r in rows if r[0] == name and r[2] is None]
        fake = [r for r in rows if r[0] == name and r[2] is not None]
        per = lambda rs, fam=None: 1000*sum(sum(fam in (None, e[0]) for e in r[3]) for r in rs)/max(1, sum(r[9] for r in rs))
        fams = sorted({e[0] for r in real+fake for e in r[3]})
        early = [x for r in real for x in r[10]]
        out["detectors"][name] = {
            "figures": sum(len(r[3]) for r in real), "per_1000_bars": round(per(real), 1),
            "per_1000_bars_shuffled": round(per(fake), 1),
            "real_to_shuffled": round(per(real)/max(1e-9, per(fake)), 2),
            "by_family_per_1000": {f: [round(per(real, f), 1), round(per(fake, f), 1)] for f in fams},
            "vanishing_share": round(sum(r[4] for r in real)/max(1, sum(r[5] for r in real)), 3),
            "early_dating_bars_median": float(np.median(early)) if early else None,
            "prefix_checks": sum(r[7] for r in real), "prefix_failures": int(sum(r[6] for r in real)),
            "seconds_per_1000_bars": round(1000*sum(r[8] for r in real)/sum(r[9] for r in real), 2)}
    # Agreement on head and shoulders between the two causal implementations.
    a_, b_ = ({(r[1], e) for r in rows if r[0] == n and r[2] is None for e in r[3] if e[0] in ("hs", "ihs")}
              for n in ("neurotrader888", "prototipo Quant (confirmado)"))
    both = sum(any(t == u and e[0] == f[0] and iou(e[1:3], f[1:3]) >= .5 for u, f in b_) for t, e in a_)
    out["head_shoulders_agreement"] = {"neurotrader888": len(a_), "prototype": len(b_), "shared": both}
    Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
