"""Upstream cases run against Quant's contract.

Adapted from TalyxTerminal (Apache-2.0), commit d24906dfe47a4798a931ce7824e06b8b2844c7d5:
tests/unit/test_market_bar_grid.py, test_market_trading_dates.py and test_market_sources.py.
"""
from datetime import date

import pandas as pd
import pytest

from src.data.corporate_actions import adjust_as_of, normalize_actions, symbol_on
from tests.data_fixtures import LATE, daily_raw, dataset, quarter_hours

RENAMES = {"name_changes": [
    {"old_symbol": "FB", "new_symbol": "META", "process_date": "2022-06-09"},
    {"old_symbol": "ANTM", "new_symbol": "ELV", "process_date": "2022-06-28"},
    {"old_symbol": "SAME", "new_symbol": "SAME", "process_date": "2023-01-03"}]}


def test_daily_bar_label_is_local_midnight_and_close_is_the_session_close():
    bar = dataset(daily_raw("2025-11-13", "2025-11-13"), "2025-11-13", "2025-11-14").bars.iloc[0]
    assert (bar.timestamp, bar.close_time) == (pd.Timestamp("2025-11-13T05:00Z"), pd.Timestamp("2025-11-13T21:00Z"))


def test_us_half_day_has_four_hourly_bars_ending_at_the_early_close():
    bars = dataset(quarter_hours("2025-11-28", "09:30", "17:00"), "2025-11-28", "2025-11-29", "1Hour").bars
    assert bars.open_time.dt.strftime("%H:%M").tolist() == ["14:30", "15:30", "16:30", "17:30"]
    assert bars.close_time.iloc[-1] == pd.Timestamp("2025-11-28T18:00Z")


def test_aggregation_keeps_the_bucket_containing_the_first_trade():
    raw = quarter_hours("2025-04-01")
    bars = dataset(raw.iloc[1:], "2025-04-01", "2025-04-02", "1Hour").bars
    assert bars.timestamp.iloc[0] == pd.Timestamp("2025-04-01T13:30Z")
    assert bars.quality_flag.iloc[0] == "missing_slots"


def test_cash_dividend_requires_the_previous_sessions_raw_close():
    action = {"symbol": "T", "rate": 1.0, "ex_date": "2025-02-10", "process_date": "2025-02-20"}
    actions = normalize_actions({"cash_dividends": [action]}, LATE)
    window = ("2025-02-05", "2025-02-11")
    complete = dataset(daily_raw("2025-02-05", "2025-02-10", [100.]*4), *window)
    assert adjust_as_of(complete, actions, LATE, dividends=True).bars.close.tolist() == [99, 99, 99, 100]
    gap = dataset(daily_raw("2025-02-05", "2025-02-10", [100.]*3, skip={"2025-02-07"}), *window)
    with pytest.raises(ValueError, match="2025-02-07"):
        adjust_as_of(gap, actions, LATE, dividends=True)


def test_renames_join_fb_and_meta_but_not_a_later_user_of_the_ticker():
    actions = normalize_actions(RENAMES, LATE)
    assert symbol_on(actions, "META", date(2022, 6, 8)) == "FB"
    assert symbol_on(actions, "META", date(2022, 6, 9)) == "META"
    assert symbol_on(actions, "ELV", date(2020, 3, 3)) == "ANTM"
    assert symbol_on(actions, "SAME", date(2020, 3, 3)) == "SAME"
    assert symbol_on(actions, "FB", date(2025, 7, 1)) == "FB"
    with pytest.raises(ValueError, match="META"):
        symbol_on(actions, "FB", date(2020, 3, 3))
