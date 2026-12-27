"""Synthetic OHLCV with known geometric patterns (ground truth by construction).

A pattern is a list of anchor pivots in units of its height. The close follows
the anchors plus AR(1) noise pinned to zero at each anchor; then the price
crosses the pattern line and keeps going. ``brk`` is the first close beyond
the true line, computed on the generated closes. Fixtures only: this measures
geometry and timing, never market usefulness.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

# (x, y) anchors: x in fractions of the pattern length, y in units of height.
# line: indices of the two anchors that define the line whose crossing confirms.
TEMPLATES = {
    "hs": dict(a=[(0, -.35), (.17, .60), (.33, .22), (.5, 1.), (.67, .22), (.85, .60)], line=(2, 4), up=False),
    "ihs": dict(a=[(0, 1.35), (.17, .40), (.33, .78), (.5, 0.), (.67, .78), (.85, .40)], line=(2, 4), up=True),
    "double_top": dict(a=[(0, -.5), (.28, 1.), (.55, 0.), (.82, 1.)], line=(2, 2), up=False),
    "double_bottom": dict(a=[(0, 1.5), (.28, 0.), (.55, 1.), (.82, 0.)], line=(2, 2), up=True),
    "tri_asc": dict(a=[(0, -.4), (.15, 1.), (.3, 0.), (.47, 1.), (.62, .37), (.77, 1.), (.88, .68)], line=(1, 5), up=True),
    "tri_desc": dict(a=[(0, 1.4), (.15, 0.), (.3, 1.), (.47, 0.), (.62, .63), (.77, 0.), (.88, .32)], line=(1, 5), up=False),
    "tri_sym": dict(a=[(0, -.4), (.12, 1.), (.28, 0.), (.45, .79), (.6, .22), (.75, .60), (.87, .40)], line=(1, 5), up=True),
    "wedge_rise": dict(a=[(0, -.4), (.12, .55), (.28, 0.), (.45, .76), (.6, .42), (.75, .95), (.87, .77)], line=(2, 6), up=False),
    "wedge_fall": dict(a=[(0, 1.4), (.12, .45), (.28, 1.), (.45, .24), (.6, .58), (.75, .05), (.87, .23)], line=(2, 6), up=True),
    "rectangle": dict(a=[(0, -.4), (.12, 1.), (.28, 0.), (.45, 1.), (.6, 0.), (.75, 1.), (.88, 0.)], line=(1, 5), up=True),
    "bull_flag": dict(a=[(0, 0.), (.64, 1.), (.73, .80), (.82, .93), (.91, .73)], line=(1, 3), up=True, h=2.),
    "bear_flag": dict(a=[(0, 1.), (.64, 0.), (.73, .20), (.82, .07), (.91, .27)], line=(1, 3), up=False, h=2.),
}
# Shapes that break one defining rule of a pattern. Any label is a false positive.
NEAR_MISS = {
    "flat_head": dict(a=[(0, -.35), (.17, 1.), (.33, .2), (.5, .62), (.67, .2), (.83, 1.), (.93, .65)], line=(1, 5), up=True),
    "broadening": dict(a=[(0, .2), (.12, .55), (.28, .42), (.45, .78), (.6, .2), (.75, 1.), (.88, 0.)], line=(1, 5), up=True),
    "stairs_up": dict(a=[(0, 0.), (.15, .38), (.3, .14), (.48, .68), (.64, .44), (.83, 1.), (.93, .7)], line=(1, 5), up=True),
    "uneven_tops": dict(a=[(0, -.5), (.28, .55), (.55, .15), (.82, 1.1)], line=(1, 1), up=True),
}
PRE, POST = 35, 25


@dataclass
class Case:
    kind: str            # pattern family, near-miss name or "random_walk"
    positive: bool
    bars: pd.DataFrame
    start: int = -1
    prev: int = -1       # last-but-one anchor pivot
    last: int = -1       # last anchor pivot
    brk: int = -1        # first close beyond the true line
    line: tuple = (0., 0.)  # slope, intercept (log price) of the confirming line
    anchors: tuple = ()


def _ohlcv(log_close: np.ndarray, sigma: float, rng) -> pd.DataFrame:
    close = np.exp(log_close)
    open_ = np.r_[close[0], close[:-1]] * np.exp(rng.normal(0, .15*sigma, len(close)))
    wick = lambda: np.exp(np.abs(rng.normal(0, .35*sigma, len(close))))
    high, low = np.maximum(open_, close)*wick(), np.minimum(open_, close)/wick()
    volume = np.round(1e6*np.exp(rng.normal(0, .3, len(close))))
    return pd.DataFrame({"timestamp": pd.date_range("2020-01-01", periods=len(close), freq="D", tz="UTC"),
                         "open": open_, "high": high, "low": low, "close": close, "volume": volume})


def _noise(n: int, scale: float, rng) -> np.ndarray:
    e = rng.normal(0, scale, n)
    for i in range(1, n):
        e[i] += .5*e[i-1]
    return e


def random_walk(rng, n: int = 150) -> Case:
    sigma, vol = rng.uniform(.010, .018), 1.
    steps = np.empty(n)
    for i in range(n):          # GARCH-like volatility clustering
        steps[i] = vol*sigma*rng.standard_t(5)*.77
        vol = np.sqrt(.1 + .08*(steps[i]/sigma)**2 + .82*vol**2)
    return Case("random_walk", False, _ohlcv(np.log(100)+np.cumsum(steps), sigma, rng))


def shaped(kind: str, rng, positive: bool = True) -> Case:
    spec = (TEMPLATES if positive else NEAR_MISS)[kind]
    for _ in range(500):
        sigma = rng.uniform(.008, .013)
        length = int(rng.integers(45, 85))
        height = rng.uniform(8, 12)*sigma*np.sqrt(length/60)*spec.get("h", 1.)
        x = np.array([a[0] for a in spec["a"]]) + np.r_[0, rng.normal(0, .012, len(spec["a"])-1)]
        y = np.array([a[1] for a in spec["a"]]) + np.r_[0, rng.normal(0, .025, len(spec["a"])-1)]
        pos = PRE + np.round(x*length).astype(int)
        if (np.diff(pos) < 4).any():
            continue
        i1, i2 = spec["line"]
        slope = 0. if i1 == i2 else (y[i2]-y[i1])/(pos[i2]-pos[i1])
        inter = y[i1] - slope*pos[i1]
        end, sign = PRE+length+POST, 1 if spec["up"] else -1
        target = pos[-1] + max(4, int(.13*length))
        goal = slope*target + inter + sign*.18/spec.get("h", 1.)
        ax = np.r_[pos, target, end-1]
        ay = np.r_[y, goal, goal + sign*rng.uniform(.2, .7)]
        path = np.interp(np.arange(PRE, end), ax, ay)*height
        noise = _noise(len(path), .4*sigma, rng)
        knots = np.r_[pos, end-1]-PRE
        noise -= np.interp(np.arange(len(path)), knots, noise[knots])
        body = path+noise
        drift = (ay[1]-ay[0])*height/60
        pre = np.cumsum(rng.normal(drift, sigma, PRE))
        log = np.r_[pre-pre[-1]+body[0]-drift, body]
        # Anchors must really be local extremes of the generated close.
        ok = all((np.argmax if y[j] > y[j-1] else np.argmin)(log[p-2:p+3]) == 2
                 for j, p in enumerate(pos[1:], 1))
        beyond = sign*(log - (slope*np.arange(end)+inter)*height) > 0
        after = np.flatnonzero(beyond[pos[-1]:])
        inside = not beyond[pos[max(i1, i2)]+1:pos[-1]].any()
        if ok and (inside or not positive) and len(after):
            base = np.log(100)
            return Case(kind, positive, _ohlcv(log+base, sigma, rng), int(pos[0]), int(pos[-2]), int(pos[-1]),
                        int(pos[-1]+after[0]), (slope*height, inter*height+base), tuple(int(p) for p in pos))
    raise RuntimeError(f"no valid sample for {kind}")


def make_cases(seed: int, per_pattern: int, near_miss: int, walks: int) -> list[Case]:
    rng = np.random.default_rng(seed)
    cases = [shaped(k, rng) for k in TEMPLATES for _ in range(per_pattern)]
    cases += [shaped(k, rng, False) for k in NEAR_MISS for _ in range(near_miss)]
    return cases + [random_walk(rng) for _ in range(walks)]
