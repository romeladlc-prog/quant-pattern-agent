"""Does the real/shuffled frequency ratio of run_real.py measure figures? No.

    python poc/chart_patterns/run_control.py --out control.json

Positive control suggested by the independent review (#8, comment 8109944615):
series packed with planted figures against random walks, both compared with
their own shuffled candles. A useful ratio would be clearly above 1 for the first.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).resolve().parents[2])]
import numpy as np
import pandas as pd

from evaluate import detect, episodes
from run_real import FAST, shuffled
from synth import make_cases

SERIES, CHUNKS = 12, 10


def chain(cases):
    """Consecutive cases as one continuous series."""
    parts, last = [], 100.
    for case in cases:
        part = case.bars.copy()
        part[["open", "high", "low", "close"]] *= last/part.close.iloc[0]
        last = part.close.iloc[-1]
        parts.append(part)
    out = pd.concat(parts, ignore_index=True)
    out["timestamp"] = pd.date_range("2000-01-01", periods=len(out), freq="D", tz="UTC")
    return out


def count(args):
    bars, seed = args
    fake = shuffled(bars, np.random.default_rng(seed))
    return [[len(episodes(detect(n, b)[0])) for b in (bars, fake)] for n in FAST]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    total, out = SERIES*CHUNKS, {"series": SERIES, "figures_per_series": CHUNKS}
    for label, cases in (("figuras plantadas", make_cases(991, total//12, 0, 0)),
                         ("paseos aleatorios", make_cases(991, 0, 0, total))):
        order = np.random.default_rng(5).permutation(total).reshape(SERIES, CHUNKS)
        with ProcessPoolExecutor(a.jobs) as pool:
            n = np.array(list(pool.map(count, [(chain([cases[i] for i in row]), k) for k, row in enumerate(order)])))
        draws = np.random.default_rng(0).integers(0, SERIES, (2000, SERIES))
        out[label] = {}
        for j, name in enumerate(FAST):
            boot = n[draws, j].sum(1)
            out[label][name] = {"ratio": round(float(n[:, j, 0].sum()/n[:, j, 1].sum()), 2),
                                "ci95": [round(float(v), 2) for v in np.percentile(boot[:, 0]/boot[:, 1], [2.5, 97.5])]}
    Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False))
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
