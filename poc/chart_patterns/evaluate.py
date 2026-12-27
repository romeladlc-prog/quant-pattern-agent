"""Shared scoring: prefix replay, episodes, matching and metrics."""
from __future__ import annotations

from collections import Counter, defaultdict

import numpy as np

from adapters import DETECTORS, FAMILIES, POINT, REPLAY
from synth import TEMPLATES

FIRST, STEP = 40, 2          # replay from bar 40, every 2 bars
LATE = 10                    # a detection counts from the last-but-one pivot to this many bars after the break
FAKE = ("error", "hang")


def iou(a, b):
    inter = min(a[1], b[1])-max(a[0], b[0])
    return max(0, inter)/max(1, max(a[1], b[1])-min(a[0], b[0]))


def replay(fn, bars):
    """First prefix where each detection shows up, and which ones later vanish."""
    first, n = {}, len(bars)
    cuts = list(range(FIRST, n, STEP))
    cuts += [] if cuts[-1] == n-1 else [n-1]
    now = set()
    for t in cuts:
        now = {d[:3] for d in fn(bars.iloc[:t+1].reset_index(drop=True), slow=False) if d[3] is None}
        for d in now:
            first.setdefault(d, t)
    gone = set(first)-now
    timed = [d for d in fn(bars) if d[3] is not None and d[3] < n]
    return [(*d, t) for d, t in first.items()]+timed, len(gone), len(first)


def detect(name, bars):
    """Causal detections plus the plain full-series run used by the authors."""
    fn = DETECTORS[name]
    full = [d for d in fn(bars) if d[0] not in FAKE]
    if name in REPLAY:
        causal, gone, seen = replay(fn, bars)
    else:
        causal, gone, seen = full, 0, len(full)
    return causal, full, gone, seen


def episodes(dets, point=False):
    """Merge repeated labels of the same figure; keep the earliest availability."""
    out = []
    for d in sorted(dets, key=lambda d: (d[0], d[3] if d[3] is not None else d[2])):
        d = list(d)
        for e in (e for e in out[::-1] if e[0] == d[0]):
            if iou(e[1:3], d[1:3]) >= .5 or (point and d[1] <= e[2]+1):
                e[2] = max(e[2], d[2]) if point else e[2]
                break
        else:
            out.append(d)
    return out


def score(case, eps, causal, point=False):
    """(true positive episode or None, number of false positives)."""
    hit = None
    for e in eps:
        if not case.positive or e[0] != case.kind:
            continue
        place = point or iou(e[1:3], (case.start, case.brk)) >= .4
        when = case.prev <= (e[3] if causal else e[2]) <= case.brk+LATE if (causal or point) else True
        if place and when and (hit is None or (e[3] or 0) < (hit[3] or 0)):
            hit = e
    return hit, len(eps)-(hit is not None)


def metrics(rows, families):
    """Precision, recall, F1 over the families a library claims to detect."""
    pos = [r for r in rows if r["kind"] in families]
    tp = sum(r["hit"] for r in pos)
    fp = sum(r["fp"] for r in rows)
    p, r = tp/max(1, tp+fp), tp/max(1, len(pos))
    return p, r, 2*p*r/max(1e-9, p+r)


def interval(rows, families, rng, draws=400):
    f = [metrics([rows[i] for i in rng.integers(0, len(rows), len(rows))], families)[2] for _ in range(draws)]
    return [round(float(v), 3) for v in np.percentile(f, [2.5, 97.5])]


def summarize(name, rows, rng):
    fams = FAMILIES.get(name, set(TEMPLATES))
    out = {"cases": len(rows)}
    for mode in ("causal", "full"):
        part = [dict(kind=r["kind"], hit=r[mode][0], fp=r[mode][1]) for r in rows]
        p, r, f = metrics(part, fams)
        out[mode] = {"precision": round(p, 3), "recall": round(r, 3), "f1": round(f, 3),
                     "f1_ci95": interval(part, fams, rng)}
    delays = [r["delay"] for r in rows if r["delay"] is not None]
    noise = [r for r in rows if r["kind"] == "random_walk"]
    out["delay_vs_break_median"] = float(np.median(delays)) if delays else None
    out["delay_vs_break_p90"] = float(np.percentile(delays, 90)) if delays else None
    out["false_per_1000_bars_random_walk"] = round(1000*sum(r["causal"][1] for r in noise)
                                                   / max(1, sum(r["n"] for r in noise)), 1)
    near = [r for r in rows if not r["positive"] and r["kind"] != "random_walk"]
    out["false_per_near_miss"] = round(sum(r["causal"][1] for r in near)/max(1, len(near)), 2)
    seen = sum(r["seen"] for r in rows)
    out["vanishing_share"] = round(sum(r["gone"] for r in rows)/max(1, seen), 3)
    out["early_dating_bars_median"] = float(np.median([x for r in rows for x in r["early"]] or [0]))
    by = defaultdict(list)
    for r in rows:
        if r["kind"] in fams:
            by[r["kind"]].append(r["causal"][0])
    labels = Counter()
    for r in rows:
        labels.update(r["fp_by"])
    out["by_family"] = {k: {"n": len(v), "recall": round(sum(v)/len(v), 2),
                            "precision": round(sum(v)/max(1, sum(v)+labels[k]), 2)} for k, v in by.items()}
    return out
