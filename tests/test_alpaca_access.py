"""Request parameters, SIP cut, pacing, error reasons and the sanitized report. No network."""
import json

import pandas as pd
import pytest
from alpaca.common.exceptions import APIError
from alpaca.data.historical import StockHistoricalDataClient

import validate_alpaca_access as smoke
from src.data import alpaca_client as client
from src.data.corporate_actions import download_actions
from tests.data_fixtures import daily_raw, dataset

NOW = pd.Timestamp("2025-06-02T15:00Z")
KEY = "fake-key-for-tests"


class Response:
    def __init__(self, status):
        self.response = type("R", (), {"status_code": status})()


@pytest.fixture
def requests(monkeypatch):
    seen = []

    class Client:
        error = None

        def __init__(self, key, secret): pass

        def get_stock_bars(self, request):
            seen.append(request)
            if Client.error is not None:
                raise Client.error
            return type("Bars", (), {"df": daily_raw("2025-05-01", "2025-05-30", symbol="ARM")})()
    monkeypatch.setattr(client, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setattr(client, "StockHistoricalDataClient", Client)
    for name in ("ALPACA_API_KEY", "ALPACA_SECRET_KEY", "ALPACA_BASE_URL"):
        monkeypatch.setenv(name, KEY)
    return seen, Client


@pytest.fixture(autouse=True)
def fresh_limiter(monkeypatch):
    monkeypatch.setattr(client, "LIMITER", client.RateLimiter())


def test_request_is_raw_and_sip_end_is_cut(requests):
    seen, _ = requests
    raw = client.download_raw_bars("ARM", "2025-05-01", "2025-06-03", feed="sip", now=NOW)
    assert seen[0].adjustment.value == "raw" and seen[0].feed.value == "sip"
    assert pd.Timestamp(raw.attrs["end"]) == NOW - client.SIP_DELAY
    iex = client.download_raw_bars("ARM", "2025-05-01", "2025-06-03", feed="iex", now=NOW)
    assert pd.Timestamp(iex.attrs["end"]) == pd.Timestamp("2025-06-03", tz="UTC")
    with pytest.raises(ValueError, match="15 minutos"):
        client.download_raw_bars("ARM", NOW - pd.Timedelta(minutes=5), NOW, feed="sip", now=NOW)
    with pytest.raises(ValueError, match="Ajuste"):
        client.download_raw_bars("ARM", "2025-05-01", "2025-06-03", adjustment="total")


def test_dataset_download_carries_contract_metadata(requests):
    data = client.download_dataset("arm", "2025-05-01", "2025-05-31", feed="sip")
    assert (data.meta.symbol, data.meta.feed, data.meta.adjustment) == ("ARM", "sip", "raw")
    assert data.bars.available_at.gt(data.bars.close_time).all() and data.meta.missing_sessions == ()


@pytest.mark.parametrize("status,text,reason", [
    (403, "subscription does not permit querying recent SIP data", "feed_not_permitted"),
    (403, "forbidden.", "forbidden"), (401, "unauthorized", "unauthorized"), (429, "too many", "rate_limited")])
def test_errors_have_a_reason_and_never_switch_feed(requests, status, text, reason):
    seen, fake = requests
    fake.error = APIError(json.dumps({"message": f"{text} {KEY}"}), Response(status))
    with pytest.raises(client.AlpacaAccessError) as caught:
        client.download_raw_bars("ARM", "2025-05-01", "2025-05-31", feed="sip", now=NOW)
    assert (caught.value.reason, caught.value.status) == (reason, status)
    assert KEY not in str(caught.value) and [r.feed.value for r in seen] == ["sip"]


def test_limiter_waits_for_the_window():
    now, slept = [0.], []

    def sleep(seconds):
        slept.append(seconds)
        now[0] += seconds
    limiter = client.RateLimiter(calls=2, now=lambda: now[0], sleep=sleep)
    for _ in range(5):
        limiter.wait()
    assert slept == [60, 60] and limiter.total == 5


def test_real_sdk_client_is_paced_on_every_page():
    sdk = StockHistoricalDataClient("k", "s")
    pages = [{"bars": {}, "next_page_token": "x"}, {"bars": {}, "next_page_token": None}]
    sdk._one_request = lambda *a, **k: pages.pop(0)
    client.throttled(sdk)
    from alpaca.data.requests import StockBarsRequest
    sdk.get_stock_bars(StockBarsRequest(symbol_or_symbols="T", timeframe=client._alpaca_timeframe("1Day"),
                                        start=NOW - pd.Timedelta(days=5)))
    assert client.LIMITER.total == 2 and sdk._retry * sdk._retry_wait >= 60


def test_feed_comparison_reports_only_aggregates():
    raw = daily_raw("2025-01-02", "2025-03-14")
    window = ("2025-01-02", "2025-03-15")
    thin = raw.assign(volume=raw.volume*.02)
    out = smoke.compare_feeds(dataset(thin, *window, feed="iex"), dataset(raw, *window))
    assert out["close_diff_bps_median"] == 0 and out["volume_iex_over_sip_median"] == .02
    assert out["pivots_jaccard"] in (None, 1.0) and out["bars_common"] == len(raw)


def test_failed_report_is_sanitized(requests):
    _, fake = requests
    fake.error = APIError(json.dumps({"message": f"forbidden {KEY}"}), Response(403))
    report = smoke.run(["ARM"], NOW, None)
    assert [c["status"] for c in report["checks"]] == ["failed", "failed"]
    assert KEY not in json.dumps(report)


def test_actions_query_covers_late_process_dates_and_filters_by_ex_date(requests, monkeypatch):
    seen = []

    class Actions:
        error = None

        def __init__(self, key, secret, raw_data): pass

        def get_corporate_actions(self, request):
            seen.append(request)
            if Actions.error is not None:
                raise Actions.error
            rows = [{"symbol": "ARM", "rate": .1, "ex_date": ex, "process_date": process} for ex, process in
                    (("2025-04-30", "2025-05-02"), ("2025-05-01", "2025-05-20"), ("2025-05-30", "2025-08-15"))]
            return {"cash_dividends": rows}
    monkeypatch.setattr("alpaca.data.historical.corporate_actions.CorporateActionsClient", Actions)
    first, last = pd.Timestamp("2025-05-01").date(), pd.Timestamp("2025-05-30").date()
    actions = download_actions(["ARM"], first, last)
    assert [str(day) for day in actions.ex_date] == ["2025-05-01", "2025-05-30"]
    assert seen[0].start < first and str(seen[0].end) >= "2025-08-15"
    Actions.error = APIError(json.dumps({"message": f"forbidden {KEY}"}), Response(403))
    with pytest.raises(client.AlpacaAccessError) as caught:
        download_actions(["ARM"], first, last)
    assert caught.value.reason == "forbidden" and KEY not in str(caught.value)


def test_actions_follow_every_page_and_keep_types_the_sdk_does_not_model(requests, monkeypatch):
    row = {"symbol": "ARM", "rate": .1, "ex_date": "2025-05-05", "process_date": "2025-05-05"}
    split = {"symbol": "ARM", "new_rate": 5, "old_rate": 1, "ex_date": "2025-05-06", "process_date": "2025-05-06"}
    pages = [{"corporate_actions": {"cash_dividends": [row]*1000}, "next_page_token": "a"},
             {"corporate_actions": {"cash_dividends": [row]*374, "capital_gains_distributions": [row]},
              "next_page_token": "b"},
             {"corporate_actions": {"forward_splits": [split]}, "next_page_token": None}]
    sent = []

    def send(self, method, url, opts, retry):
        sent.append(dict(opts["params"]))
        return pages[len(sent) - 1]
    monkeypatch.setattr("alpaca.common.rest.RESTClient._one_request", send)
    day = pd.Timestamp("2025-05-05").date()
    actions = download_actions(["ARM"], day, pd.Timestamp("2025-05-30").date())
    assert actions.type.value_counts().to_dict() == {
        "cash_dividend": 1374, "capital_gains_distribution": 1, "forward_split": 1}
    assert [p.get("page_token") for p in sent] == [None, "a", "b"] and client.LIMITER.total == 3
