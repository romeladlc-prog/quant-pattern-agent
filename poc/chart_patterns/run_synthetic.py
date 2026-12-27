"""Score every detector on synthetic figures with known truth.

    python poc/chart_patterns/run_synthetic.py --out results.json [--detectors a,b]
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import sys
import time

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).resolve().parents[2])]
import numpy as np

from adapters import DETECTORS, POINT
from evaluate import detect, episodes, score, summarize
from synth import make_cases


def one(args):
    name, case = args
    start = time.perf_counter()
    DETECTORS[name](case.bars)
    seconds = time.perf_counter()-start
    causal, full, gone, seen = detect(name, case.bars)
    point = name in POINT
    a, b = episodes(causal, point), episodes(full, point)
    hit, fp = score(case, a, True, point)
    hit_full, fp_full = score(case, b, False, point)
    false = {}
    for e in a:
        if e is not hit:
            false[e[0]] = false.get(e[0], 0)+1
    return dict(kind=case.kind, positive=case.positive, n=len(case.bars), causal=(hit is not None, fp),
                full=(hit_full is not None, fp_full), delay=hit[3]-case.brk if hit else None, gone=gone,
                seen=seen, early=[d[3]-d[2] for d in causal], fp_by=false, seconds=seconds)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--detectors", default=",".join(DETECTORS))
    ap.add_argument("--seed", type=int, default=20261227)
    ap.add_argument("--per-pattern", type=int, default=20)
    ap.add_argument("--near-miss", type=int, default=15)
    ap.add_argument("--walks", type=int, default=60)
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    cases = make_cases(a.seed, a.per_pattern, a.near_miss, a.walks)
    result = {"seed": a.seed, "cases": len(cases), "bars": sum(len(c.bars) for c in cases), "detectors": {}}
    with ProcessPoolExecutor(a.jobs) as pool:
        for name in a.detectors.split(","):
            rows = list(pool.map(one, [(name, c) for c in cases], chunksize=4))
            res = summarize(name, rows, np.random.default_rng(0))
            res["ms_per_1000_bars"] = round(1e6*sum(r["seconds"] for r in rows)/sum(r["n"] for r in rows), 1)
            result["detectors"][name] = res
            c = res["causal"]
            print(f"{name:30s} P {c['precision']:.2f} R {c['recall']:.2f} F1 {c['f1']:.2f} {c['f1_ci95']} "
                  f"| full F1 {res['full']['f1']:.2f} | delay {res['delay_vs_break_median']} "
                  f"| RW/1000 {res['false_per_1000_bars_random_walk']} | gone {res['vanishing_share']} "
                  f"| early {res['early_dating_bars_median']} | {res['ms_per_1000_bars']} ms", flush=True)
            Path(a.out).write_text(json.dumps(result, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
