"""Throwaway prototype: classic chart figures on top of Quant's own swings.

It checks how far the existing base (causal zigzag with ``confirmation_index``,
ATR, close-based confirmation) goes with a thin geometric layer. NOT part of
src/patterns and not a proposal of final thresholds: every constant was set
before scoring and never tuned.

Provenance: the head-and-shoulders balance/symmetry rules and the idea of a
provisional last shoulder adapt ``check_hs_pattern`` of
neurotrader888/TechnicalAnalysisAutomation (MIT, (c) 2023 neurotrader888,
da99c20b, head_shoulders.py). The rest is written for this prototype.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from src.structure.swings import atr, atr_reversal_swings

EQUAL, FLAT, MIN_BARS, MAX_BARS, TTL = .15, .15, 15, 130, 15
CONFIRM_ATR = .1   # close beyond the line by this many ATR


@dataclass
class Figure:
    family: str
    start: int
    last: int                 # last pivot used
    detected: int             # bar where the candidate became known
    up: bool                  # side of the confirming break
    line: tuple               # confirming line (slope, intercept), log price
    stop: float               # close beyond this invalidates
    state: str = "candidate"
    closed: int = -1          # bar of confirmation / invalidation / expiry

    def level(self, i):
        return self.line[0]*i + self.line[1]


def _line(a, b):
    slope = (b[1]-a[1])/(b[0]-a[0])
    return slope, a[1]-slope*a[0]


def _fit(points):
    x, y = np.array(points).T
    slope, inter = np.polyfit(x, y, 1)
    return (slope, inter), float(np.abs(y-slope*x-inter).max())


def reversal(p):
    """Double top/bottom (4 pivots) and head and shoulders (6), top or bottom."""
    out = []
    s = 1 if p[-1][2] else -1                  # +1: figure made of tops
    q = [(i, s*v) for i, v, _ in p]
    if len(q) >= 4:
        o, t1, v, t2 = q[-4:]
        h = max(t1[1], t2[1])-v[1]
        if h > 0 and abs(t1[1]-t2[1]) <= EQUAL*h and o[1] < v[1]+.2*h and \
                1/3 <= (t2[0]-v[0])/(v[0]-t1[0]) <= 3:
            out.append(("double_top" if s > 0 else "double_bottom", o[0], (0., s*v[1]),
                        s*(max(t1[1], t2[1])+.1*h)))
    if len(q) >= 6:
        o, ls, a1, hd, a2, rs = q[-6:]
        neck = _line(a1, a2)
        h = hd[1]-(neck[0]*hd[0]+neck[1])
        if h > 0 and hd[1] > max(ls[1], rs[1])+EQUAL*h and \
                ls[1] >= .5*(rs[1]+a2[1]) and rs[1] >= .5*(ls[1]+a1[1]) and \
                .4 <= (rs[0]-hd[0])/(hd[0]-ls[0]) <= 2.5 and o[1] < min(a1[1], a2[1])+.2*h and \
                abs(a1[1]-a2[1]) <= .35*h:
            out.append(("hs" if s > 0 else "ihs", o[0], (s*neck[0], s*neck[1]), s*hd[1]))
    return out


def channel(p):
    """Triangles, wedges, rectangle: two fitted lines over the last 5-6 pivots."""
    for k in (6, 5):
        if len(p) < k:
            continue
        w = p[-k:]
        highs, lows = [(i, v) for i, v, t in w if t], [(i, v) for i, v, t in w if not t]
        (su, bu), eu = _fit(highs)
        (sl, bl), el = _fit(lows)
        x0, x1 = w[0][0], w[-1][0]
        h0, h1 = su*x0+bu-sl*x0-bl, su*x1+bu-sl*x1-bl
        if h0 <= 0 or h1 <= .1*h0 or max(eu, el) > EQUAL*h0:
            continue
        du, dl = su*(x1-x0)/h0, sl*(x1-x0)/h0   # drift of each side in heights
        up, lo, narrow = (su, bu), (sl, bl), h1 < .75*h0
        fu, fl = abs(du) <= FLAT, abs(dl) <= FLAT
        if fu and fl:
            name = "rectangle"
        elif not narrow:
            continue
        elif fu and dl > 0:
            name = "tri_asc"
        elif fl and du < 0:
            name = "tri_desc"
        elif du < 0 < dl:
            name = "tri_sym"
        elif du > 0 and dl > 0:
            name = "wedge_rise"
        elif du < 0 and dl < 0:
            name = "wedge_fall"
        else:
            continue
        return name, p[-k-1][0] if len(p) > k else x0, up, lo
    return None


def flag(p, i, close):
    """Pole (last big leg) plus a small counter-trend channel of 3-4 pivots."""
    for k in (4, 3):
        if len(p) < k+1:
            continue
        base, tip, rest = p[-k-1], p[-k], p[-k+1:]
        s = 1 if tip[2] else -1
        pole, width = s*(tip[1]-base[1]), tip[0]-base[0]
        depth = s*tip[1]-min(s*r[1] for r in rest)
        same = [r for r in rest if r[2] == tip[2]]
        if pole <= 0 or depth > .5*pole or i-tip[0] > .8*width or i-tip[0] < 5 or not same:
            continue
        line = _line(tip[:2], same[-1][:2])
        if s*line[0] <= 0:
            return ("bull_flag" if s > 0 else "bear_flag"), base[0], line, s*(s*tip[1]-.5*pole), s > 0
    return None


def candidates(p, i, close):
    found = [(f, st, ln, stop, f in ("double_bottom", "ihs")) for f, st, ln, stop in reversal(p)]
    ch = channel(p)
    if ch:
        name, start, up, lo = ch
        found += [(name, start, up, lo, True), (name, start, lo, up, False)]
    fl = flag(p, i, close)
    return found + ([fl] if fl else [])


def scan(bars, atr_multiple: float = 1.5) -> list[Figure]:
    """Walk the bars once. At bar i only pivots confirmed by i, plus the running
    extreme since the last one, are visible."""
    log = bars.assign(**{c: np.log(bars[c]) for c in ("open", "high", "low", "close")})
    close, high, low = (log[c].to_numpy() for c in ("close", "high", "low"))
    rng = atr(log).to_numpy()
    swings = atr_reversal_swings(log, atr_multiple).to_dict("records")
    known, figures, seen, k = [], [], set(), 0
    open_: list[Figure] = []
    for i in range(len(close)):
        while k < len(swings) and swings[k]["confirmation_index"] <= i:
            r = swings[k]
            known.append((r["bar_index"], r["price_level"], r["type"] == "swing_high"))
            k += 1
        if len(known) < 3 or np.isnan(rng[i]):
            continue
        for f in list(open_):
            s, tol = (1 if f.up else -1), CONFIRM_ATR*rng[i]
            stop = f.stop if np.isscalar(f.stop) else f.stop[0]*i+f.stop[1]
            if s*(close[i]-f.level(i)) > tol:
                f.state = "confirmed"
            elif s*(close[i]-stop) < -tol:
                f.state = "invalidated"
            elif i-f.last > TTL:
                f.state = "expired"
            if f.state != "candidate":
                f.closed = i
                open_.remove(f)
        j, _, top = known[-1]
        seg = low[j+1:i+1] if top else high[j+1:i+1]
        views = [known]
        if len(seg) >= 3:                       # provisional last pivot
            e = j+1+int(seg.argmin() if top else seg.argmax())
            if e < i:
                views.append(known+[(e, (low if top else high)[e], not top)])
        for p in views:
            for fam, start, line, stop, up in candidates(p, i, close):
                key = (fam, start, up)
                if key in seen or not MIN_BARS <= i-start <= MAX_BARS:
                    continue
                fig = Figure(fam, start, p[-1][0], i, up, line, stop)
                s = 1 if up else -1
                if s*(close[i-1]-fig.level(i-1)) > 0:
                    continue                    # the break had already happened
                seen.add(key)
                figures.append(fig)
                if s*(close[i]-fig.level(i)) > CONFIRM_ATR*rng[i]:
                    fig.state, fig.closed = "confirmed", i
                else:
                    open_.append(fig)
    return figures
