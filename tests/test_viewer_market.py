"""Viewer over the Alpaca client: invented answers in Alpaca's shape, no network."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.data import market_calendar as mc
from src.data.alpaca_client import AlpacaAccessError
from src.data.corporate_actions import normalize_actions
from src.viewer import market
from src.viewer.snapshot import SnapshotError

NY = "America/New_York"
NOW = pd.Timestamp("2024-08-09 14:00", tz=NY).tz_convert("UTC")
EX_DATE = pd.Timestamp("2024-06-10").date()


def answer(symbol, start, end, timeframe, feed):
    """RAW bars that fall ten times on ``EX_DATE`` for NVDA, like the real split."""
    rng = np.random.default_rng(len(symbol) + len(timeframe))
    stamps = []
    for day in mc.sessions(start.tz_convert(NY).date(), end.tz_convert(NY).date()):
        stamps += ([pd.Timestamp(day, tz=NY)] if timeframe == "1Day" else
                   list(pd.date_range(*mc.session_bounds(day), freq="15min", inclusive="left")))
    index = pd.DatetimeIndex(stamps).tz_convert("UTC")
    index = index[(index >= start) & (index < end)]
    split = np.array([symbol == "NVDA" and stamp.tz_convert(NY).date() >= EX_DATE for stamp in index])
    close = 1000*np.exp(np.cumsum(rng.normal(0, .02 if timeframe == "1Day" else .004, len(index))))/np.where(split, 10, 1)
    opened = close*np.exp(rng.normal(0, .003, len(index)))
    raw = pd.DataFrame({"open": opened, "high": np.maximum(opened, close)*1.002, "low": np.minimum(opened, close)*.998,
                        "close": close, "volume": 1000.}, index=pd.MultiIndex.from_product([[symbol], index], names=["symbol", "timestamp"]))
    raw.attrs.update(feed=feed, end=end.isoformat())
    return raw


@pytest.fixture(scope="module")
def data():
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(market, "HISTORY", {"1Day": 700, "4Hour": 130, "1Hour": 60})
        patch.setattr(market, "download_raw_bars", answer)
        patch.setattr(market, "download_actions", lambda symbols, first, last: normalize_actions(
            {"forward_splits": [{"symbol": "NVDA", "ex_date": str(EX_DATE), "new_rate": 10, "old_rate": 1}],
             "cash_dividends": [{"symbol": "SPY", "ex_date": "2024-06-21", "rate": 1.7}]}, NOW))
        return market.download("NVDA", "sip", NOW)


def test_market_snapshot_is_labelled_and_adjusted(data):
    snapshot = market.market_snapshot(data, "1Day")
    context = snapshot["context"]
    assert (context["feed"], context["source"], context["is_synthetic"]) == ("sip", "alpaca", False)
    assert (context["adjustment"], context["benchmark"]) == ("split_asof", "SPY")
    assert snapshot["price_adjustments"][0]["split_ratio"] == 10
    assert snapshot["data_status"]["unexplained_jumps"] == []
    assert snapshot["series"]["relative_return_20"]["status"] != "not_evaluable"


def test_an_earlier_date_keeps_the_prices_of_that_date(data):
    before = pd.Timestamp("2024-06-05 21:00", tz=NY).tz_convert("UTC")
    raw = data.asset["1Day"].bars
    snapshot = market.market_snapshot(data, "1Day", before)
    assert snapshot["bars"]["close"][-1] == pytest.approx(raw.close[raw.available_at <= before].iloc[-1])
    assert snapshot["price_adjustments"] == []


@pytest.mark.parametrize("timeframe", ["1Hour", "4Hour", "1Week"])
def test_every_timeframe_is_served(data, timeframe):
    snapshot = market.market_snapshot(data, timeframe)
    assert snapshot["context"]["timeframe"] == timeframe and snapshot["data_status"]["unexplained_jumps"] == []


@pytest.mark.parametrize("when,code", [("2030-01-01", "as_of_out_of_range"), ("2020-01-01", "insufficient_history")])
def test_dates_outside_the_download_fail_with_a_code(data, when, code):
    with pytest.raises(SnapshotError) as caught:
        market.market_snapshot(data, "1Day", pd.Timestamp(when, tz="UTC"))
    assert caught.value.code == code


def test_downloads_are_shared_for_a_few_minutes_and_failures_are_not_kept(data):
    asked, now = [], [NOW]

    def fetch(ticker, feed, at):
        asked.append((ticker, feed))
        if len(asked) == 1:
            raise AlpacaAccessError("no", "unauthorized", 401)
        return market.Download({}, None, data.actions, at)

    store = market.MarketData(fetch, lambda: now[0])
    with pytest.raises(SnapshotError) as caught:
        store.get("NVDA", "sip")
    assert (caught.value.code, caught.value.status) == ("provider_unauthorized", 502)
    first = store.get("NVDA", "sip")
    assert store.get("NVDA", "sip") is first
    store.get("NVDA", "iex")
    now[0] += market.MAX_AGE/2
    assert store.get("NVDA", "sip", NOW) is first
    assert store.get("NVDA", "sip", now[0] + market.MAX_AGE) is first  # the future is refused later, not downloaded
    renewed = store.get("NVDA", "sip", now[0])
    assert renewed is not first
    now[0] += market.MAX_AGE
    assert store.get("NVDA", "sip") is not renewed
    assert asked == [("NVDA", "sip")]*2 + [("NVDA", "iex")] + [("NVDA", "sip")]*2


@pytest.mark.parametrize("since,now,changed", [
    ("2024-08-09 14:00", "2024-08-09 14:20", True),
    ("2024-08-09 20:10", "2024-08-09 20:30", True),  # the daily bar becomes final at 20:16
    ("2024-08-09 20:20", "2024-08-12 03:59", False),  # weekend
    ("2024-08-09 20:20", "2024-08-12 04:20", True),
    ("2024-07-03 17:20", "2024-07-05 03:00", False),  # early close and holiday
])
def test_a_download_lasts_while_no_market_opens(since, now, changed):
    assert market.may_have_changed(pd.Timestamp(since, tz=NY), pd.Timestamp(now, tz=NY)) is changed


def test_a_provider_message_never_carries_the_keys(monkeypatch):
    monkeypatch.setenv("ALPACA_SECRET_KEY", "clave-secreta")

    def fetch(*_):
        raise AlpacaAccessError("fallo con clave-secreta", "other", None)

    with pytest.raises(SnapshotError) as caught:
        market.MarketData(fetch).get("NVDA", "sip")
    assert "clave-secreta" not in caught.value.message


def test_api_serves_market_data_through_the_worker(data, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from src.viewer.api import SnapshotService, create_app

    monkeypatch.setattr(market, "missing_keys", lambda: False)
    service = SnapshotService(workers=1)
    try:
        store = market.MarketData(lambda *_: data, lambda: NOW)
        client = TestClient(create_app(service, data=store), base_url="http://localhost")
        assert all(feed["available"] for feed in client.get("/api/v1/contexts").json()["feeds"])
        answer = client.get("/api/v1/snapshot?ticker=NVDA&timeframe=1Week&feed=sip")
        assert answer.status_code == 200 and not answer.json()["context"]["is_synthetic"]
        late = client.get("/api/v1/snapshot?ticker=NVDA&timeframe=1Week&feed=sip&as_of=2030-01-01T00:00:00Z")
        assert (late.status_code, late.json()["error"]["code"]) == (422, "as_of_out_of_range")
    finally:
        service.close()
