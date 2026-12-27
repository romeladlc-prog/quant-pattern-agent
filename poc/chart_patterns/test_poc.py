"""Offline checks of the scoring harness and the prototype.

    python -m pytest poc/chart_patterns/test_poc.py -q
Tests of external libraries are skipped when their clones are absent.
"""
from pathlib import Path
import sys

sys.path[:0] = [str(Path(__file__).parent), str(Path(__file__).resolve().parents[2])]
import numpy as np
import pytest

import adapters
from adapters import ccp, cprl, neuro, pal, prototype, prototype_candidate, stock_pattern, zeta
from evaluate import episodes, score
from synth import TEMPLATES, Case, make_cases, shaped

RNG = np.random.default_rng(7)
CASES = [shaped(k, RNG) for k in TEMPLATES]
needs = lambda name: pytest.mark.skipif(not (adapters.EXT/name).exists(), reason=f"{name} not cloned")


def test_episodes_keep_other_families_and_merge_repeats():
    dets = [("hs", 10, 50, 50), ("hs", 11, 51, 51), ("tri_sym", 10, 50, 50), ("hs", 80, 120, 120)]
    assert sorted(e[0] for e in episodes(dets)) == ["hs", "hs", "tri_sym"]


def test_score_rejects_wrong_family_place_and_time():
    case = Case("hs", True, None, start=10, prev=40, last=50, brk=55)
    assert score(case, [["hs", 12, 55, 55]], True) == (["hs", 12, 55, 55], 0)
    for wrong in (["ihs", 12, 55, 55], ["hs", 60, 90, 60], ["hs", 12, 55, 80], ["hs", 12, 55, 30]):
        assert score(case, [wrong], True) == (None, 1)


def test_truth_break_is_the_first_close_beyond_the_line():
    for case in CASES:
        up = TEMPLATES[case.kind]["up"]
        log = np.log(case.bars.close.to_numpy())
        side = (log - (case.line[0]*np.arange(len(log))+case.line[1]))*(1 if up else -1)
        assert side[case.brk] > 0 and (side[case.last:case.brk] <= 0).all()


def same_prefix(fn, bars, cuts=(60, 75, 90, 105)):
    """Every detection dated by t must be identical when the data stop at t."""
    full = fn(bars)
    for t in cuts:
        if t < len(bars):
            part = fn(bars.iloc[:t+1].reset_index(drop=True))
            assert sorted(d for d in part if d[3] <= t) == sorted(d for d in full if d[3] <= t)


@pytest.mark.parametrize("fn", [prototype, prototype_candidate])
def test_prototype_is_causal_and_scale_free(fn):
    for case in CASES:
        same_prefix(fn, case.bars)
        scaled = case.bars.copy()
        scaled[["open", "high", "low", "close"]] *= 37.
        assert fn(scaled) == fn(case.bars)


@needs("neuro-ta")
def test_neurotrader_is_causal():
    for case in CASES:
        same_prefix(neuro, case.bars)


@needs("zeta")
def test_zeta_availability_rule():
    """Row t needs 3 (or 10) later bars: with only t bars it is not there yet."""
    rows = [d for c in (CASES[3], CASES[6]) for d in zeta(c.bars)]
    assert rows and all(d[3] >= d[2] for d in rows)


@needs("pal")
def test_price_action_lib_availability_rules_match_replay():
    case = CASES[9]
    full = [d for d in pal(case.bars) if d[3] is not None and d[3] < len(case.bars)]
    assert full
    for d in full[::25]:
        before = {x[:3] for x in pal(case.bars.iloc[:d[3]].reset_index(drop=True))}
        at = {x[:3] for x in pal(case.bars.iloc[:d[3]+1].reset_index(drop=True))}
        assert d[:3] in at and d[:3] not in before


@needs("ccp")
def test_crypto_channel_availability_rule_matches_replay():
    """Its flat-slope limit is absolute, so near price 100 it never fires; use cents."""
    walk = make_cases(3, 0, 0, 12)
    checked = 0
    for case in walk:
        assert not [d for d in ccp(case.bars) if d[0] == "rectangle"]
        case.bars[["open", "high", "low", "close"]] *= .01
        for d in (d for d in ccp(case.bars) if d[3] is not None and d[3] < len(case.bars)):
            before = {x[:3] for x in ccp(case.bars.iloc[:d[3]].reset_index(drop=True))}
            at = {x[:3] for x in ccp(case.bars.iloc[:d[3]+1].reset_index(drop=True))}
            assert d[:3] in at and d[:3] not in before
            checked += 1
    assert checked


@needs("stock-pattern")
def test_stock_pattern_incremental_pivots_match_plain_use():
    """Filtering pivots by formation bar equals running the library on the prefix."""
    mod = adapters._load("stock-pattern/src", "utils")
    df = CASES[0].bars.rename(columns=str.capitalize).set_index("Timestamp")
    pivots = mod.get_max_min(df)
    formed = df.index.get_indexer(pivots.index)+5
    for t in (60, 80, 100):
        assert mod.get_max_min(df.iloc[:t+1]).equals(pivots[formed <= t])


@pytest.mark.skipif(not (adapters.EXT/"cprl/bridge").exists(), reason="bridge not built, see build_cprl.sh")
def test_cprl_confirmed_matches_never_vanish():
    found = 0
    for case in CASES:
        final = set(cprl(case.bars))
        for cut in range(60, len(case.bars), 10):
            part = set(cprl(case.bars.iloc[:cut].reset_index(drop=True)))
            found += len(part)
            assert part <= final
    assert found
