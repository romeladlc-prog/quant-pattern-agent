"""Adapters: run each audited library, unmodified and with its defaults.

They import the external clones (see fetch_repos.py); no external code lives
here. Every adapter returns tuples (family, start, end, available). ``end`` is
the bar the library itself dates the figure at; ``available`` is None when it
must be found by replaying prefixes.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import importlib
import io
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import types
import warnings

import numpy as np
import pandas as pd

os.environ.setdefault("MPLBACKEND", "Agg")
warnings.filterwarnings("ignore")
EXT = Path(os.environ.get("CHART_REPOS", "/home/user/ext"))


def _load(folder: str, module: str):
    path = str(EXT/folder)
    if path not in sys.path:
        sys.path.append(path)
    return importlib.import_module(module)


# --- neurotrader888/TechnicalAnalysisAutomation (MIT): causal by design ------
def neuro(bars, order=5):
    hs, fl = _load("neuro-ta", "head_shoulders"), _load("neuro-ta", "flags_pennants")
    data = np.log(bars.close.to_numpy())
    out = []
    try:
        tops, bottoms = hs.find_hs_patterns(data, order)
        out += [("hs", p.start_i, p.break_i, p.break_i) for p in tops]
        out += [("ihs", p.start_i, p.break_i, p.break_i) for p in bottoms]
    except Exception:
        out.append(("error", 0, 0, 0))
    try:
        bull, bear, bullp, bearp = fl.find_flags_pennants_trendline(data, order)
        out += [("bull_flag", p.base_x, p.conf_x, p.conf_x) for p in bull+bullp]
        out += [("bear_flag", p.base_x, p.conf_x, p.conf_x) for p in bear+bearp]
    except Exception:
        out.append(("error", 0, 0, 0))
    return out


# --- nashit8421/price-action-lib (MIT) ---------------------------------------
PAL = {"head_and_shoulders": ("hs", "left_shoulder", "right_shoulder"),
       "inverse_head_and_shoulders": ("ihs", "left_shoulder", "right_shoulder"),
       "double_top": ("double_top", "first_peak", "second_peak"),
       "double_bottom": ("double_bottom", "first_trough", "second_trough"),
       "ascending_triangle": ("tri_asc", "start", "end"), "descending_triangle": ("tri_desc", "start", "end"),
       "symmetrical_triangle": ("tri_sym", "start", "end"), "rising_wedge": ("wedge_rise", "start", "end"),
       "falling_wedge": ("wedge_fall", "start", "end"), "rectangle": ("rectangle", "start", "end")}


def pal(bars, slow=True):
    """Rectangles and flags loop over every bar, but when each one becomes
    known follows from the code (window end + 1; pole end + 20), so prefix
    replay can skip them (slow=False). test_poc.py checks both rules."""
    mod = _load("pal", "price_action_lib.patterns.chart_patterns")
    det = mod.ChartPatterns()
    df = bars.set_index("timestamp")[["open", "high", "low", "close", "volume"]]
    where = {t: i for i, t in enumerate(df.index)}
    out = []
    for fn in ("detect_head_and_shoulders", "detect_inverse_head_and_shoulders", "detect_double_tops_bottoms",
               "detect_triangles", "detect_wedges") + (("detect_flags_pennants", "detect_rectangles") if slow else ()):
        for r in getattr(det, fn)(df.copy()).to_dict("records"):
            if r["pattern"] == "flag":
                fam, a, b = ("bull_flag" if r["type"] == "bullish" else "bear_flag"), "flagpole_start", "flag_end"
                known = where[r["flagpole_end"]]+20
            else:
                fam, a, b = PAL[r["pattern"]]
                known = where[r[b]]+1 if fam == "rectangle" else None
            out.append((fam, where[r[a]], where[r[b]], known))
    return out


# --- sroehling/ChartPatternRecognitionLib (MIT, C++): see build_cprl.sh -------
def cprl(bars, slow=True):
    """Only matches with a breakout or breakdown: the library also redraws the
    unfinished ones on the last bar, so those change with every new bar."""
    day = bars.timestamp.dt.tz_localize(None).to_numpy().astype("datetime64[D]").astype(int)
    with tempfile.NamedTemporaryFile("w", suffix=".csv") as f:
        bars[["open", "high", "low", "close"]].set_axis(day).to_csv(f, header=False)
        f.flush()
        text = subprocess.run([str(EXT/"cprl/bridge"), f.name], check=True, capture_output=True, text=True).stdout
    rows = (line.split(",") for line in text.splitlines())
    return [(fam, int(a), int(b), None) for fam, a, b, confirmed in rows if confirmed == "1"]


# --- tysoncung/crypto-chart-patterns (MIT) -----------------------------------
CCP = {"HS": "hs", "IHS": "ihs", "DT": "double_top", "DB": "double_bottom", "ASCENDING_TRIANGLE": "tri_asc",
       "DESCENDING_TRIANGLE": "tri_desc", "SYMMETRICAL_TRIANGLE": "tri_sym", "RISING_WEDGE": "wedge_rise",
       "FALLING_WEDGE": "wedge_fall", "BULL_FLAG": "bull_flag", "BEAR_FLAG": "bear_flag",
       "HORIZONTAL_CHANNEL": "rectangle"}


def ccp(bars, slow=True):
    """The channel search only reports a window 20 bars after it ends."""
    base = _load("ccp", "pattern_detector").PatternDetector()
    more = _load("ccp", "enhanced_patterns").EnhancedPatternDetector()
    df = bars.rename(columns={"timestamp": "t", "open": "o", "high": "h", "low": "l", "close": "c",
                              "volume": "v"}).set_index("t")
    try:
        extrema = base.get_max_min(df)
    except (ValueError, IndexError):
        return []
    found = dict(base.find_patterns(extrema)) | more.detect_triangle_patterns(extrema, df) \
        | more.detect_wedge_patterns(extrema) | more.detect_flag_patterns(df, extrema) \
        | (more.detect_channel_patterns(df) if slow else {})
    return [(CCP[k], int(a), int(b), int(b)+20 if k == "HORIZONTAL_CHANNEL" else None)
            for k, v in found.items() if k in CCP for a, b in v]


# --- zeta-zetra/chart_patterns (no license: measured, never reusable) --------
def _zeta(module, name):
    parent = EXT/"_zeta"
    parent.mkdir(exist_ok=True)
    link = parent/"chart_patterns"
    if not link.exists():
        link.symlink_to(EXT/"zeta")
    if str(parent) not in sys.path:
        sys.path.append(str(parent))
    return getattr(importlib.import_module(f"chart_patterns.chart_patterns.{module}"), name)


def zeta(bars):
    """Thresholds are absolute and set for EURUSD, so prices are fed near 1.1.
    A row t reads pivots that need 3 more bars (10 for head and shoulders)."""
    df = bars[["open", "high", "low", "close"]]*(1.1/bars.close.iloc[0])
    out, n = [], len(df)
    with redirect_stdout(io.StringIO()):
        for fam, mod, fn, col, kw, delay in (
                ("hs", "head_and_shoulders", "find_head_and_shoulders", "hs_idx", {}, 10),
                ("ihs", "inverse_head_and_shoulders", "find_inverse_head_and_shoulders", "ihs_idx", {}, 10),
                ("double_top", "doubles", "find_doubles_pattern", "double_idx", {"double": "tops"}, 3),
                ("double_bottom", "doubles", "find_doubles_pattern", "double_idx", {"double": "bottoms"}, 3),
                ("tri_asc", "triangles", "find_triangle_pattern", None, {"triangle_type": "ascending"}, 3),
                ("tri_desc", "triangles", "find_triangle_pattern", None, {"triangle_type": "descending"}, 3),
                ("tri_sym", "triangles", "find_triangle_pattern", None, {"triangle_type": "symmetrical"}, 3)):
            res = _zeta(mod, fn)(df.copy(), **kw)
            for t in np.flatnonzero(res.chart_type.to_numpy() != ""):
                idx = res[col].iloc[t] if col else np.r_[res.triangle_high_idx.iloc[t], res.triangle_low_idx.iloc[t]]
                out.append((fam, int(min(idx)), int(t), min(int(t)+delay, n-1)))
    return out


# --- white07S/TradingPatternScanner (CC BY-NC-SA: never reusable) ------------
def tps(bars):
    mod = _load("tps", "tradingpatterns.tradingpatterns")
    mod.np = types.SimpleNamespace(nan=None)    # pandas 3 rejects text in float columns
    df = bars.rename(columns=str.capitalize)
    out = []
    for fn, col, names in (
            (mod.detect_head_shoulder, "head_shoulder_pattern",
             {"Head and Shoulder": "hs", "Inverse Head and Shoulder": "ihs"}),
            (mod.detect_triangle_pattern, "triangle_pattern",
             {"Ascending Triangle": "tri_asc", "Descending Triangle": "tri_desc"})):
        for t, v in enumerate(fn(df.copy())[col]):
            if v in names:
                out.append((names[v], max(0, t-2), t, min(t+1, len(df)-1) if "Shoulder" in v else t))
    return out


# --- BennyThadikaran/stock-pattern (GPL-3.0): measured only ------------------
def stock_pattern(bars, first=40):
    """Judges only the last bar, so it is run once per bar with the pivots
    already formed there (its window reads 5 bars after the pivot)."""
    mod = _load("stock-pattern/src", "utils")
    df = bars.rename(columns=str.capitalize).set_index("Timestamp")
    pivots = mod.get_max_min(df)
    formed = df.index.get_indexer(pivots.index)+5
    where = {t: i for i, t in enumerate(df.index)}
    fams = (("hs", mod.find_hns), ("ihs", mod.find_reverse_hns), ("double_top", mod.find_double_top),
            ("double_bottom", mod.find_double_bottom), ("tri", mod.find_triangles),
            ("bull_flag", mod.find_bullish_flag), ("bear_flag", mod.find_bearish_flag))
    names = {"Ascending": "tri_asc", "Descending": "tri_desc", "Symmetric": "tri_sym"}
    out = []

    def stop(*_):
        raise TimeoutError
    old = signal.signal(signal.SIGALRM, stop)
    for t in range(first, len(df)):
        known, part = pivots[formed <= t], df.iloc[:t+1]
        if len(known) < 3:
            continue
        for fam, fn in fams:
            signal.setitimer(signal.ITIMER_REAL, 1.)   # some searches can loop forever
            try:
                r = fn("X", part, known, {})
            except TimeoutError:
                r = None
                out.append(("hang", t, t, t))
            except Exception:
                r = None
                out.append(("error", t, t, t))
            finally:
                signal.setitimer(signal.ITIMER_REAL, 0)
            if r:
                out.append((names.get(r.get("alt_name"), fam), where[r["start"]], t, t))
    signal.signal(signal.SIGALRM, old)
    return out


# --- Prototype on Quant's swings ---------------------------------------------
def prototype(bars, state="confirmed"):
    from causal_geometry import scan
    figs = scan(bars)
    if state == "candidate":
        return [(f.family, f.start, f.detected, f.detected) for f in figs]
    return [(f.family, f.start, f.closed, f.closed) for f in figs if f.state == "confirmed"]


def prototype_candidate(bars):
    return prototype(bars, "candidate")


DETECTORS = {"neurotrader888": neuro, "price-action-lib": pal, "crypto-chart-patterns": ccp,
             "ChartPatternRecognitionLib": cprl, "chart_patterns (zeta)": zeta, "TradingPatternScanner": tps, "stock-pattern": stock_pattern,
             "prototipo Quant (candidato)": prototype_candidate, "prototipo Quant (confirmado)": prototype}
REPLAY = {"price-action-lib", "crypto-chart-patterns", "ChartPatternRecognitionLib"}   # availability needs prefix replay
POINT = {"TradingPatternScanner"}                       # labels single bars, not figures
FAMILIES = {"neurotrader888": {"hs", "ihs", "bull_flag", "bear_flag"},
            "chart_patterns (zeta)": {"hs", "ihs", "double_top", "double_bottom", "tri_asc", "tri_desc", "tri_sym"},
            "ChartPatternRecognitionLib": {"double_bottom", "tri_asc", "tri_desc", "tri_sym", "wedge_rise",
                                           "wedge_fall", "rectangle"},
            "TradingPatternScanner": {"hs", "ihs", "tri_asc", "tri_desc"},
            "stock-pattern": {"hs", "ihs", "double_top", "double_bottom", "tri_asc", "tri_desc", "tri_sym",
                              "bull_flag", "bear_flag"}}
