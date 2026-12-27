"""Splits, dividends, total return, ticker changes and declared universes."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from src.data import market_calendar as mc
from src.data.corporate_actions import (Member, Universe, adjust_as_of, normalize_actions, symbol_on,
                                        total_return_index)
from tests.data_fixtures import LATE, daily_raw, dataset

SPLIT = {"symbol": "T", "new_rate": 10, "old_rate": 1, "ex_date": "2025-03-12", "process_date": "2025-03-12"}
DIVIDEND = {"symbol": "T", "rate": 2.0, "ex_date": "2025-03-12", "process_date": "2025-04-01"}


def ts(text):
    return pd.Timestamp(text, tz=mc.NY).tz_convert("UTC")


def bars(close, **kwargs):
    return dataset(daily_raw("2025-03-10", "2025-03-14", close, **kwargs), "2025-03-10", "2025-03-15")


def test_split_removes_false_return_and_keeps_raw_and_dollar_volume():
    raw = bars([1000, 1000, 100, 101, 102])
    adjusted = adjust_as_of(raw, normalize_actions({"forward_splits": [SPLIT]}, LATE), LATE)
    assert raw.bars.close.pct_change().min() == pytest.approx(-.9)
    assert adjusted.bars.close.pct_change().abs().max() < .02
    assert np.allclose(adjusted.bars.close*adjusted.bars.volume, raw.bars.close*raw.bars.volume)
    assert adjusted.meta.adjustment == "split_asof" and adjusted.meta.adjustment_asof == LATE
    assert raw.meta.adjustment == "raw" and raw.meta.content_hash != adjusted.meta.content_hash


def test_later_split_never_changes_an_earlier_snapshot():
    raw, actions = bars([1000, 1000, 100, 101, 102]), normalize_actions({"forward_splits": [SPLIT]}, LATE)
    eve = ts("2025-03-11 21:00")
    with_split, without = (adjust_as_of(raw, a, eve) for a in (actions, actions.iloc[:0]))
    assert with_split.meta.content_hash == without.meta.content_hash
    assert with_split.bars.close.tolist() == [1000, 1000]


def test_reverse_split_direction():
    action = {**SPLIT, "new_rate": 1, "old_rate": 10}
    adjusted = adjust_as_of(bars([1, 1, 10, 10, 10]), normalize_actions({"reverse_splits": [action]}, LATE), LATE)
    assert adjusted.bars.close.tolist() == [10]*5


def test_dividend_adjustment_and_total_return_agree():
    raw, actions = bars([100, 100, 98, 98, 98]), normalize_actions({"cash_dividends": [DIVIDEND]}, LATE)
    adjusted = adjust_as_of(raw, actions, LATE, dividends=True)
    assert adjusted.bars.close.pct_change().abs().max() < 1e-12
    assert np.allclose(total_return_index(raw, actions, LATE), 1)
    assert adjust_as_of(raw, actions, LATE).bars.close.tolist() == raw.bars.close.tolist()


def test_total_return_with_split_and_prefix_stability():
    raw, actions = bars([1000, 1000, 100, 110, 110]), normalize_actions({"forward_splits": [SPLIT]}, LATE)
    index = total_return_index(raw, actions, LATE)
    assert index.tolist() == pytest.approx([1, 1, 1, 1.1, 1.1])
    assert total_return_index(raw, actions, ts("2025-03-11 21:00")).tolist() == index.tolist()[:2]


def test_known_at_is_observed_only_when_recorded_before_the_ex_date():
    before = normalize_actions({"forward_splits": [SPLIT]}, ts("2025-03-01 12:00")).iloc[0]
    after = normalize_actions({"forward_splits": [SPLIT]}, LATE).iloc[0]
    assert (before.known_basis, before.known_at) == ("observed", ts("2025-03-01 12:00"))
    assert (after.known_basis, after.known_at) == ("reconstructed", ts("2025-03-12"))


def test_unsupported_ambiguous_or_duplicated_actions_are_refused():
    raw = bars([100]*5)
    spin = {"source_symbol": "T", "source_rate": 1, "new_symbol": "S", "new_rate": .5,
            "ex_date": "2025-03-12", "process_date": "2025-03-12"}
    for payload in ({"spin_offs": [spin]}, {"forward_splits": [SPLIT, SPLIT]}):
        with pytest.raises(ValueError):
            adjust_as_of(raw, normalize_actions(payload, LATE), LATE)
    same_day = normalize_actions({"forward_splits": [SPLIT], "cash_dividends": [DIVIDEND]}, LATE)
    with pytest.raises(ValueError, match="ambiguas"):
        adjust_as_of(raw, same_day, LATE, dividends=True)
    assert adjust_as_of(raw, same_day, LATE).bars.close.iloc[0] == 10
    actions = normalize_actions({"forward_splits": [SPLIT]}, LATE)
    with pytest.raises(ValueError, match="RAW"):
        adjust_as_of(adjust_as_of(raw, actions, LATE), actions, LATE)
    week = dataset(daily_raw("2025-03-10", "2025-03-14"), "2025-03-10", "2025-03-15", "1Week")
    with pytest.raises(ValueError, match="semana"):
        adjust_as_of(week, actions, LATE)


def test_universe_is_dated_and_must_declare_bias():
    universe = Universe("piloto", (Member("A", date(2020, 1, 1), date(2022, 1, 1)), Member("B", date(2021, 1, 1))),
                        False, "Cohorte elegida hoy; sin deslistados.")
    assert universe.members_on(date(2021, 6, 1)) == ("A", "B")
    assert universe.members_on(date(2022, 1, 1)) == ("B",)
    with pytest.raises(ValueError, match="sesgo"):
        Universe("x", (), False, " ")


def test_dividend_listed_twice_counts_once_and_different_amounts_add():
    raw = bars([100, 100, 98, 98, 98])
    twice = normalize_actions({"cash_dividends": [DIVIDEND, {**DIVIDEND, "process_date": "2025-04-30"}]}, LATE)
    assert adjust_as_of(raw, twice, LATE).bars.close.tolist() == raw.bars.close.tolist()
    with pytest.warns(UserWarning, match="2025-03-12"):
        assert adjust_as_of(raw, twice, LATE, dividends=True).bars.close.iloc[0] == pytest.approx(98)
    with pytest.warns(UserWarning, match="2025-03-12"):
        assert np.allclose(total_return_index(raw, twice, LATE), 1)
    special = normalize_actions({"cash_dividends": [{**DIVIDEND, "rate": 1.5}, {**DIVIDEND, "rate": .5}]}, LATE)
    assert np.allclose(adjust_as_of(raw, special, LATE, dividends=True).bars.close, 98)
    assert np.allclose(total_return_index(raw, special, LATE), 1)


def test_capital_gains_block_total_return_but_not_a_split_adjustment():
    raw, actions = bars([100]*5), normalize_actions({"capital_gains_distributions": [DIVIDEND]}, LATE)
    assert adjust_as_of(raw, actions, LATE).bars.close.tolist() == [100]*5
    with pytest.raises(ValueError, match="capital_gains"):
        total_return_index(raw, actions, LATE)
    with pytest.raises(ValueError, match="símbolo"):
        normalize_actions({"reorganizations": [{"process_date": "2025-03-12"}]}, LATE)


def test_missing_fields_have_one_representation_whatever_the_answer_holds():
    rename = {"old_symbol": "A", "new_symbol": "B", "process_date": "2025-03-12"}
    alone = normalize_actions({"cash_dividends": [DIVIDEND]}, LATE)
    mixed = normalize_actions({"cash_dividends": [DIVIDEND], "forward_splits": [SPLIT], "name_changes": [rename]}, LATE)
    for frame in (alone, mixed, normalize_actions({}, LATE)):
        assert frame.dtypes[["split_ratio", "cash", "new_symbol"]].astype(str).tolist() == ["float64", "float64", "object"]
    assert alone.new_symbol.iloc[0] is None and mixed.loc[mixed.type.eq("cash_dividend"), "new_symbol"].iloc[0] is None


def test_a_delisted_company_is_found_by_its_ticker_on_a_past_date():
    actions = normalize_actions({"name_changes": [
        {"old_symbol": "VIAC", "new_symbol": "PARA", "process_date": "2022-02-17"},
        {"old_symbol": "BNZI", "new_symbol": "PARA", "process_date": "2026-08-07"}]}, LATE)
    before = date(2022, 2, 16)
    assert symbol_on(actions, "PARA", before) == "BNZI"
    assert symbol_on(actions, "PARA", before, as_of=date(2025, 8, 6)) == "VIAC"
    with pytest.raises(ValueError, match="as_of"):
        symbol_on(actions, "PARA", before, as_of=date(2022, 2, 15))
