"""The real-data check must detect a wrong provider or a wrong adjustment. No network."""
from dataclasses import replace
from datetime import date

import numpy as np
import pytest

import validate_corporate_actions as check
from src.data.bar_contract import seal
from src.data.corporate_actions import adjust_as_of, normalize_actions
from tests.data_fixtures import LATE, daily_raw, dataset

EX = [date(2025, 5, 8), date(2025, 5, 20)]
ACTIONS = normalize_actions({"cash_dividends": [
    {"symbol": "T", "ex_date": str(day), "process_date": str(day), "rate": 1.5} for day in EX]}, LATE)


def series():
    raw = dataset(daily_raw("2025-05-01", "2025-05-30", close=100 + np.arange(21) % 5), "2025-05-01", "2025-05-31")
    return raw, adjust_as_of(raw, ACTIONS, LATE, dividends=True)


def provider(data, factor=1.):
    """The provider's view: later actions rescale everything and prices are rounded."""
    bars = data.bars.copy()
    bars[["open", "high", "low", "close"]] = (bars[["open", "high", "low", "close"]] * factor).round(2)
    return seal(bars, replace(data.meta, adjustment="all"))


def test_later_provider_actions_and_rounding_are_not_a_difference():
    raw, ours = series()
    result = check.compare_adjustment(raw, provider(ours, .93), ours, EX)
    assert result["ex_dates"] == 2 and result["ex_dates_outside_rounding"] == []
    assert result["ex_dates_evaluable"] == 2 and result["smallest_detectable_error_pct_max"] < 1


def test_a_missing_or_doubled_dividend_is_reported_on_its_date():
    raw, ours = series()
    one = adjust_as_of(raw, ACTIONS.iloc[:1], LATE, dividends=True)
    assert check.compare_adjustment(raw, provider(one), ours, EX)["ex_dates_outside_rounding"] == [str(EX[1])]
    doubled = ACTIONS.assign(cash=[3., 1.5])
    twice = adjust_as_of(raw, doubled, LATE, dividends=True)
    assert check.compare_adjustment(raw, provider(twice), ours, EX)["ex_dates_outside_rounding"] == [str(EX[0])]


def test_different_sessions_and_late_bars_are_refused():
    raw, ours = series()
    short = seal(ours.bars.iloc[1:], ours.meta)
    with pytest.raises(ValueError, match="mismas sesiones"):
        check.compare_adjustment(raw, short, ours, EX)
    with pytest.raises(ValueError, match="2026-09-18"):
        check.bars("KO", date(2026, 9, 1), date(2026, 9, 21))


def test_rename_report_uses_listed_change_and_has_no_prices(monkeypatch):
    actions = normalize_actions({"name_changes": [
        {"old_symbol": "OLD", "new_symbol": "NEW", "process_date": "2025-05-15"}]}, LATE)
    monkeypatch.setattr(check, "download_actions", lambda symbols, start, end: actions)

    def bars(symbol, start, end, adjustment="raw", asof=None):
        first = "2025-05-15" if asof == "-" else str(start)
        raw = daily_raw(first, str(end), close=None)
        return dataset(raw, first, str(end), symbol="T")
    monkeypatch.setattr(check, "bars", bars)
    result = check.rename_check("OLD", "NEW")
    assert result["symbol_on_ok"] and result["mapped_equals_old_ticker"]
    assert result["effective"] == "2025-05-15" and result["new_ticker_sessions_before_change"] == 0


def test_published_check_separates_the_list_from_the_adjusted_bars(monkeypatch):
    raw, _ = series()
    twice = provider(adjust_as_of(raw, ACTIONS.iloc[:1].assign(cash=3.), LATE, dividends=True))
    monkeypatch.setattr(check, "bars", lambda symbol, start, end, adjustment="raw": raw if adjustment == "raw" else twice)
    monkeypatch.setattr(check, "download_actions", lambda *a: ACTIONS)
    result = check.published_check("T", EX[0], 1.5)
    assert result["listed_row_over_published"] == 1
    assert result["implied_by_adjusted_bars_over_published"] == pytest.approx(2, abs=.02)
    assert not result["matches_published"]


@pytest.mark.parametrize("cash,scale,evaluable", [(.04, 5., 0), (.4, .55, 2), (1.8, 6.6, 2)])
def test_an_absent_dividend_is_reported_whenever_it_counts_as_evaluable(cash, scale, evaluable):
    """NVDA-like prices after its splits, then KO-like and SPY-like ones."""
    raw, _ = series()
    prices = raw.bars.copy()
    prices[["open", "high", "low", "close"]] *= scale
    raw, actions = seal(prices, raw.meta), ACTIONS.assign(cash=cash)
    ours = adjust_as_of(raw, actions, LATE, dividends=True)
    absent = adjust_as_of(raw, actions.iloc[:0], LATE, dividends=True)
    later_splits = 1. if evaluable else .025
    result = check.compare_adjustment(raw, provider(absent, later_splits), ours, EX)
    assert result["ex_dates_evaluable"] == evaluable
    assert len(result["ex_dates_outside_rounding"]) == evaluable
