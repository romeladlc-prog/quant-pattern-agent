"""Viewer snapshot: contract, as-of parity and API errors. Offline, synthetic."""
from __future__ import annotations

import copy
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from src.viewer import fixtures
from src.viewer.contract import ContractError, validate_snapshot
from src.viewer.snapshot import SnapshotError, dataset_snapshot, synthetic_snapshot

NY = "America/New_York"


@pytest.fixture(scope="module")
def full():
    return synthetic_snapshot("NVDA", "1Week")


def at(text: str) -> pd.Timestamp:
    return pd.Timestamp(text, tz=NY).tz_convert("UTC")


def known_by(snapshot: dict, instant: int) -> dict:
    """What the client may show at ``instant``: the rule in docs/VIEWER_CONTRACT.md."""
    n = sum(t <= instant for t in snapshot["bars"]["available_at"])
    patterns = []
    for p in snapshot["patterns"]:
        steps = [s for s in p["timeline"] if s["known_at"] <= instant]
        if steps:
            patterns.append({**p, "timeline": steps})
    return {"bars": {k: v[:n] for k, v in snapshot["bars"].items()},
            "series": {k: v["values"][:n] for k, v in snapshot["series"].items()},
            "swings": [s for s in snapshot["swings"] if s["known_at"] <= instant], "patterns": patterns}


def test_snapshot_is_deterministic_and_labelled(full):
    assert synthetic_snapshot("NVDA", "1Week") == full
    assert full["context"]["is_synthetic"] and full["context"]["feed"] == "synthetic"
    assert full["data_status"]["state"] == "synthetic"
    assert full["series"]["hmm_p_high"]["status"] == "not_evaluable"  # 140 weeks < min_train


@pytest.mark.parametrize("when", ["2024-03-08 20:15", "2024-03-13 12:00", "2023-11-03 20:14"])
def test_filtering_equals_recomputing_as_of(full, when):
    """No layer may depend on data published after decision_at."""
    stamp = at(when)
    instant = int(stamp.timestamp())
    assert known_by(full, instant) == known_by(synthetic_snapshot("NVDA", "1Week", stamp), instant)


def test_filtering_equals_recomputing_with_fitted_models():
    stamp = at("2024-07-24 11:00")
    instant = int(stamp.timestamp())
    full, prefix = synthetic_snapshot("AMD", "1Day"), synthetic_snapshot("AMD", "1Day", stamp)
    assert prefix["series"]["hmm_p_high"]["status"] == "descriptive"
    assert known_by(full, instant) == known_by(prefix, instant)


def test_daily_bar_waits_for_the_post_market():
    day = pd.Timestamp("2024-03-08")
    before = fixtures.load("NVDA", at("2024-03-08 20:14")).bars["1Day"]
    after = fixtures.load("NVDA", at("2024-03-08 20:15")).bars["1Day"]
    assert before.timestamp.iloc[-1].tz_convert(NY).date() == (day - pd.Timedelta(days=1)).date()
    assert after.timestamp.iloc[-1].tz_convert(NY).date() == day.date()


def test_sessions_keep_new_york_time_across_dst():
    hourly = fixtures.load("NVDA", at("2022-04-15 21:00")).bars["4Hour"]
    clock = hourly.timestamp.dt.tz_convert(NY).dt.strftime("%H:%M")
    assert set(clock) == {"09:30", "13:30"}
    assert hourly.timestamp.dt.strftime("%H:%M").nunique() == 4  # UTC label moves with DST


@pytest.mark.parametrize("change", [
    lambda s: s["bars"]["available_at"].__setitem__(-1, s["context"]["as_of"] + 1),
    lambda s: s["bars"]["available_at"].__setitem__(5, s["bars"]["close_time"][5] - 1),
    lambda s: s["bars"]["close"].__setitem__(3, None),
    lambda s: s["bars"]["open_time"].reverse(),
    lambda s: s["series"]["mean_20"]["values"].pop(),
    lambda s: s["context"].__setitem__("feed", "sip"),
    lambda s: s["patterns"][0]["timeline"][-1].__setitem__("known_at", s["context"]["as_of"] + 1),
    lambda s: s["patterns"][0].__setitem__("score_kind", "probability"),
])
def test_contract_rejects_broken_snapshots(full, change):
    broken = copy.deepcopy(full)
    change(broken)
    with pytest.raises(ContractError):
        validate_snapshot(broken)


@pytest.mark.parametrize("args,code", [
    (("TSLA", "1Day", None), "unknown_context"),
    (("NVDA", "1Week", pd.Timestamp("2030-01-01", tz="UTC")), "as_of_out_of_range"),
    (("NVDA", "1Week", pd.Timestamp("2022-02-01", tz="UTC")), "insufficient_history"),
    (("NVDA", "1Hour", pd.Timestamp("2022-02-01", tz="UTC")), "insufficient_history"),
])
def test_unanswerable_requests_fail_with_a_code(args, code):
    with pytest.raises(SnapshotError) as caught:
        synthetic_snapshot(*args)
    assert caught.value.code == code


def test_api_never_serves_fixtures_as_market_data(monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from src.viewer import market
    from src.viewer.api import SnapshotService, create_app

    monkeypatch.setattr(market, "missing_keys", lambda: True)
    service = SnapshotService(workers=1)
    try:
        client = TestClient(create_app(service), base_url="http://127.0.0.1")
        for query, status, code in (
                ("ticker=NVDA&timeframe=1Week&feed=sip", 404, "feed_unavailable"),
                ("ticker=NVDA&timeframe=1Week&feed=otc", 404, "feed_unavailable"),
                ("ticker=NVDA&timeframe=1Week&session=extended", 404, "unknown_context"),
                ("ticker=TSLA&timeframe=1Week", 404, "unknown_context"),
                ("ticker=NVDA&timeframe=1Week&as_of=2024-03-08", 422, "invalid_as_of"),
                ("ticker=NVDA&timeframe=1Week&as_of=2030-01-01T00:00:00Z", 422, "as_of_out_of_range")):
            answer = client.get(f"/api/v1/snapshot?{query}")
            assert (answer.status_code, answer.json()["error"]["code"]) == (status, code)
        feeds = {f["id"]: f["available"] for f in client.get("/api/v1/contexts").json()["feeds"]}
        assert feeds == {"synthetic": True, "iex": False, "sip": False}
        answer = client.get("/api/v1/snapshot?ticker=NVDA&timeframe=1Week")
        assert answer.status_code == 200 and answer.json()["context"]["is_synthetic"]
        assert client.get("/api/v1/contexts", headers={"host": "attacker.example"}).status_code == 400
    finally:
        service.close()


def actions(*rows) -> pd.DataFrame:
    """The columns of ``src.data.corporate_actions`` that the viewer reads."""
    return pd.DataFrame([{"type": kind, "symbol": "TEST", "ex_date": pd.Timestamp(day).date(), "split_ratio": ratio,
                          "known_at": pd.Timestamp(day, tz=NY).tz_convert("UTC")} for kind, day, ratio in rows],
                        columns=["type", "symbol", "ex_date", "split_ratio", "known_at"])


NONE = actions()


def contract_datasets(ingested, **changes):
    """Invented bars in the shape of ``BarDataset``, for branches without ``src.data.bar_contract``."""
    out = {}
    for timeframe, bars in fixtures.load("NVDA", ingested).bars.items():
        from src.patterns.evidence import bar_close_times
        frame = bars.assign(open_time=bars.timestamp, close_time=bar_close_times(bars, timeframe),
                            availability_basis="reconstructed", is_complete=True)
        meta = dict(symbol="TEST", timeframe=timeframe, session="regular", feed="sip", adjustment="raw", source="alpaca",
                    currency="USD", ingested_at=ingested, calendar="test", data_version="sip-raw-test", adjustment_asof=None)
        out[timeframe] = SimpleNamespace(bars=frame, meta=SimpleNamespace(**{**meta, **changes.get(timeframe, {})}))
    return out


def test_dataset_snapshot_labels_market_data_and_counts_partial_bars():
    end = at("2024-03-15 21:00")
    datasets = contract_datasets(end)
    del datasets["4Hour"]
    datasets["1Week"].bars.loc[datasets["1Week"].bars.index[-1], "is_complete"] = False
    snapshot = dataset_snapshot(datasets, "1Week", as_of=end, actions=NONE)
    assert (snapshot["context"]["feed"], snapshot["context"]["is_synthetic"]) == ("sip", False)
    assert snapshot["data_status"]["partial_bars_excluded"] == 1
    assert snapshot["data_status"]["state"] == "current"
    late = contract_datasets(end + pd.Timedelta(days=30))
    for dataset in late.values():
        dataset.bars = dataset.bars.loc[dataset.bars.available_at <= end]
    assert dataset_snapshot(late, "1Week", as_of=end + pd.Timedelta(days=30), actions=NONE)["data_status"]["state"] == "stale"


@pytest.mark.parametrize("changes", [{"1Day": {"feed": "iex"}}, {"1Day": {"adjustment": "split"}}, {"1Day": {"symbol": "X"}},
    {"1Day": {"adjustment_asof": pd.Timestamp("2024-03-01", tz="UTC")}}])
def test_dataset_snapshot_rejects_mixed_sources(changes):
    end = at("2024-03-15 21:00")
    with pytest.raises(SnapshotError) as caught:
        dataset_snapshot(contract_datasets(end, **changes), "1Week", as_of=end, actions=NONE)
    assert caught.value.code == "mixed_sources"


@pytest.mark.parametrize("adjustment,adjusted,rows,code", [
    ("raw", None, [("forward_split", "2023-06-07", 10.)], "unadjusted_action"),
    ("raw", None, [("spin_off", "2023-06-07", None)], "unadjusted_action"),
    ("split_asof", "2024-03-16", [], "adjusted_after_as_of"),
    ("split", None, [], "adjusted_after_as_of"),  # adjusted by the provider when downloaded
    ("raw", None, [("cash_dividend", "2023-06-07", None)], None),
    ("raw", None, [("capital_gains_distribution", "2023-06-07", None)], None),
    ("split_asof", "2024-03-15 21:00", [("capital_gains_distribution", "2023-06-07", None)], None),
    ("raw", None, [("forward_split", "2024-06-07", 10.)], None),
])
def test_dataset_snapshot_refuses_prices_nobody_saw(adjustment, adjusted, rows, code):
    end, download = at("2024-03-15 21:00"), at("2024-07-01 12:00")
    meta = {"adjustment": adjustment, "ingested_at": download, "adjustment_asof": adjusted and at(adjusted)}
    datasets = contract_datasets(end, **dict.fromkeys(("1Hour", "4Hour", "1Day", "1Week"), meta))
    if code is None:
        assert dataset_snapshot(datasets, "1Week", as_of=end, actions=actions(*rows))["price_adjustments"] == []
        return
    with pytest.raises(SnapshotError) as caught:
        dataset_snapshot(datasets, "1Week", as_of=end, actions=actions(*rows))
    assert caught.value.code == code


def test_dataset_snapshot_lists_the_split_already_in_the_prices():
    end = at("2024-03-15 21:00")
    meta = {"adjustment": "split_asof", "adjustment_asof": end}
    datasets = contract_datasets(end, **dict.fromkeys(("1Hour", "4Hour", "1Day", "1Week"), meta))
    table = actions(("cash_dividend", "2023-05-01", None), ("forward_split", "2023-06-07", 10.))
    snapshot = dataset_snapshot(datasets, "1Week", as_of=end, actions=table)
    assert snapshot["context"]["adjustment_as_of"] == int(end.timestamp())
    assert snapshot["price_adjustments"] == [
        {"type": "forward_split", "known_at": int(at("2023-06-07").timestamp()), "split_ratio": 10.}]


def shifted(end, adjustment_asof, day, by=10.):
    """Bars that fall by ``by`` on ``day`` although they claim to be adjusted at ``adjustment_asof``."""
    meta = {"adjustment": "split_asof", "adjustment_asof": adjustment_asof}
    datasets = contract_datasets(end, **dict.fromkeys(("1Hour", "4Hour", "1Day", "1Week"), meta))
    for dataset in datasets.values():
        late = dataset.bars.open_time >= pd.Timestamp(day, tz=NY)
        prices = ["open", "high", "low", "close"]
        dataset.bars[prices] = dataset.bars[prices].where(~late, dataset.bars[prices]/by)
    return datasets


def test_dataset_snapshot_checks_the_adjustment_against_the_price():
    """Audit #8, second round: the split is on the table, but the series was adjusted without it."""
    end, split = at("2024-03-15 21:00"), actions(("forward_split", "2023-06-05", 10.))
    with pytest.raises(SnapshotError) as caught:
        dataset_snapshot(shifted(end, end, "2023-06-05"), "1Week", as_of=end, actions=split)
    assert caught.value.code == "unadjusted_action"
    # Nobody listed the split: it cannot be proved, so it is reported with its date.
    snapshot = dataset_snapshot(shifted(end, end, "2023-06-05"), "1Week", as_of=end, actions=NONE)
    week = snapshot["bars"]["open_time"].index(int(at("2023-06-05").timestamp()))
    assert snapshot["data_status"]["unexplained_jumps"] == [snapshot["bars"]["available_at"][week]]


def test_dataset_snapshot_declares_only_what_the_adjustment_knew():
    end = at("2024-03-15 21:00")
    meta = {"adjustment": "split_asof", "adjustment_asof": at("2024-03-01 21:00")}
    datasets = contract_datasets(end, **dict.fromkeys(("1Hour", "4Hour", "1Day", "1Week"), meta))
    with pytest.raises(SnapshotError) as caught:  # in effect between two bars, after the adjustment
        dataset_snapshot(datasets, "1Week", as_of=end, actions=actions(("forward_split", "2024-03-06", 10.)))
    assert caught.value.code == "unadjusted_action"
    for dataset in datasets.values():
        dataset.bars = dataset.bars.loc[dataset.bars.available_at <= at("2024-03-01 21:00")]
    snapshot = dataset_snapshot(datasets, "1Week", as_of=end, actions=actions(("forward_split", "2024-03-06", 10.)))
    assert snapshot["price_adjustments"] == []


def test_dataset_snapshot_finds_a_split_inside_the_last_weekly_bar():
    end = at("2024-03-15 21:00")
    datasets = {"1Week": contract_datasets(end)["1Week"]}
    with pytest.raises(SnapshotError) as caught:
        dataset_snapshot(datasets, "1Week", as_of=end, actions=actions(("forward_split", "2024-03-13", 10.)))
    assert caught.value.code == "unadjusted_action"


def test_dataset_snapshot_never_answers_beyond_the_download():
    end = at("2024-03-15 21:00")
    with pytest.raises(SnapshotError) as caught:
        dataset_snapshot(contract_datasets(end), "1Week", as_of=end + pd.Timedelta(seconds=1), actions=NONE)
    assert caught.value.code == "as_of_out_of_range"


@pytest.mark.parametrize("timeframe,when", [("1Week", "2024-07-03 12:00"), ("1Day", "2024-07-05 20:15"), ("4Hour", "2024-07-05 11:00")])
def test_filtering_equals_recomputing_with_the_bar_contract(timeframe, when):
    """Same rule over the real contract of #11: holidays, early closes and short blocks included."""
    contract = pytest.importorskip("src.data.bar_contract")
    calendar = pytest.importorskip("src.data.market_calendar")
    start, end = pd.Timestamp("2022-06-01", tz=NY), pd.Timestamp("2024-08-10", tz=NY)
    rng = np.random.default_rng(3)

    def raw(stamps):
        close = 100*np.exp(np.cumsum(rng.normal(0, .015, len(stamps))))
        opened = np.r_[100, close[:-1]]
        index = pd.MultiIndex.from_product([["TEST"], pd.DatetimeIndex(stamps)], names=["symbol", "timestamp"])
        return pd.DataFrame({"open": opened, "high": np.maximum(opened, close)*1.004, "low": np.minimum(opened, close)*.996,
                             "close": close, "volume": rng.integers(1000, 9000, len(stamps)).astype(float)}, index=index)

    days = calendar.sessions(start.date(), end.date())
    daily = raw(pd.DatetimeIndex([pd.Timestamp(d, tz=NY) for d in days]).tz_convert("UTC"))
    quarters = raw([s for d in days[-160:] for s in pd.date_range(*calendar.session_bounds(d), freq="15min", inclusive="left")])
    options = dict(symbol="TEST", start=start, end=end, feed="sip", adjustment="raw", ingested_at=end.tz_convert("UTC"))
    datasets = {tf: contract.build_dataset(quarters if tf == "4Hour" else daily, timeframe=tf, **options)
                for tf in ("4Hour", "1Day", "1Week")}
    stamp = at(when)
    instant = int(stamp.timestamp())
    full = dataset_snapshot(datasets, timeframe, as_of=end.tz_convert("UTC"), actions=NONE)
    past = known_by(dataset_snapshot(datasets, timeframe, as_of=stamp, actions=NONE), instant)
    assert past["bars"]["close"] and known_by(full, instant) == past


def test_a_later_split_never_reaches_an_earlier_snapshot():
    """The audit's case (#8, C7) over the real tables of #11 and #12."""
    contract = pytest.importorskip("src.data.bar_contract")
    corporate = pytest.importorskip("src.data.corporate_actions")
    from src.data import market_calendar as calendar

    start, end, ex_date = pd.Timestamp("2023-01-03", tz=NY), pd.Timestamp("2024-08-10", tz=NY), pd.Timestamp("2024-06-10").date()
    days = calendar.sessions(start.date(), end.date())
    close = np.array([(800 if d < ex_date else 80)*(1 + .02*np.sin(i)) for i, d in enumerate(days)])
    index = pd.MultiIndex.from_product([["TEST"], pd.DatetimeIndex([pd.Timestamp(d, tz=NY) for d in days]).tz_convert("UTC")],
                                       names=["symbol", "timestamp"])
    raw = contract.build_dataset(
        pd.DataFrame({"open": close, "high": close*1.01, "low": close*.99, "close": close, "volume": 1000.}, index=index),
        symbol="TEST", start=start, end=end, timeframe="1Day", feed="sip", adjustment="raw", ingested_at=end.tz_convert("UTC"))
    table = corporate.normalize_actions({"forward_splits": [{"symbol": "TEST", "ex_date": str(ex_date), "new_rate": 10,
                                                             "old_rate": 1}]}, end.tz_convert("UTC"))
    before, after = at("2024-06-03 21:00"), at("2024-07-01 21:00")

    def ask(dataset, as_of):
        return dataset_snapshot({"1Day": dataset}, "1Day", as_of=as_of, actions=table)

    for dataset, as_of, code in ((raw, after, "unadjusted_action"),
                                 (corporate.adjust_as_of(raw, table, after), before, "adjusted_after_as_of")):
        with pytest.raises(SnapshotError) as caught:
            ask(dataset, as_of)
        assert caught.value.code == code
    assert ask(raw, before)["bars"]["close"][-1] > 700
    assert ask(corporate.adjust_as_of(raw, table, before), before)["bars"]["close"][-1] > 700
    adjusted = ask(corporate.adjust_as_of(raw, table, after), after)
    assert max(adjusted["bars"]["close"]) < 90 and adjusted["price_adjustments"][0]["split_ratio"] == 10
    stale = corporate.adjust_as_of(raw, table.iloc[:0], after)  # adjusted with a table that lacked the split
    late = table.assign(known_at=at("2024-07-03 12:00"))  # the split was recorded after the adjustment
    for dataset, rows, as_of in ((stale, table, after), (corporate.adjust_as_of(raw, late, after), late, at("2024-07-05 21:00"))):
        with pytest.raises(SnapshotError) as caught:
            dataset_snapshot({"1Day": dataset}, "1Day", as_of=as_of, actions=rows)
        assert caught.value.code == "unadjusted_action"
    early = corporate.adjust_as_of(raw, table, at("2024-06-07 21:00"))
    assert ask(early, at("2024-06-12 21:00"))["price_adjustments"] == []
