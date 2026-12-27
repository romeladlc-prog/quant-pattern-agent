"""Cases that exist only with PR #4 and PR #29 together: a context timeframe
without closed bars (#4) and bars that carry ``available_at`` (#29)."""
import pandas as pd
import pytest

from src.patterns.checks import prefix_check
from src.patterns.engine import run_pattern_engine
from src.patterns.evidence import MTF_COLUMNS, attach_empty_timeframe, attach_timeframe, bar_close_times
from tests.test_prefix_regression import daily, late_context

DELAY = {"1Day": pd.Timedelta(hours=4, minutes=15), "1Week": pd.Timedelta(hours=4, minutes=15),
         "4Hour": pd.Timedelta(minutes=15), "1Hour": pd.Timedelta(minutes=15)}


def published(bars, timeframe):
    closes = pd.Series(pd.to_datetime(bar_close_times(bars, timeframe), utc=True)).set_axis(bars.index)
    return bars.assign(available_at=closes + DELAY[timeframe])


@pytest.mark.parametrize("delay", [pd.Timedelta(0), pd.Timedelta(hours=4)])
def test_empty_context_has_the_columns_of_an_attached_one(delay):
    closes = pd.Series(pd.date_range("2026-01-05 21:00", periods=5, tz="UTC").as_unit("ns"))
    frame = pd.DataFrame({"close_time": closes, "decision_at": closes + delay})
    attached = attach_timeframe(frame, frame.assign(**{c: 1.0 for c in MTF_COLUMNS}), "4Hour")
    empty = attach_empty_timeframe(frame, "4Hour")
    assert list(empty.columns) == list(attached.columns)
    assert empty.h4_close_time.dtype == attached.h4_close_time.dtype
    assert empty.filter(like="h4_").isna().all().all()


def test_late_context_with_availability_passes_prefix_check():
    bars = published(daily(), "1Day")
    context = {tf: published(frame, tf) for tf, frame in late_context(bars.drop(columns="available_at")).items()}
    full = run_pattern_engine("S", "1Day", bars, context_bars=context, use_quant=False)
    empty_at = []

    def run(stamp):
        decision = bars.available_at.loc[bars.timestamp.eq(stamp)].iloc[0]
        known = {tf: f.loc[f.available_at <= decision].reset_index(drop=True) for tf, f in context.items()}
        empty_at.append([tf for tf, f in known.items() if f.empty])
        return run_pattern_engine("S", "1Day", bars.loc[bars.available_at <= decision].reset_index(drop=True),
                                  context_bars=known, use_quant=False)

    reports = prefix_check(full, run, [150, 280])
    assert [r["compared"] for r in reports] == [151*14, 281*14]
    assert empty_at == [["4Hour", "1Hour"], []]
