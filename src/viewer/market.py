"""Real Alpaca bars for the viewer, under the point-in-time contract of #11.

RAW prices and corporate actions are downloaded once and kept in memory only; nothing
is written to disk. Each request adjusts them with the splits in effect at its own
``as_of``, so a replayed date never carries a later split.
"""
from __future__ import annotations

from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock

import pandas as pd

from src.data import market_calendar as mc
from src.data.alpaca_client import SIP_DELAY, AlpacaAccessError, _settings, download_raw_bars
from src.data.bar_contract import BarDataset, build_dataset, weekly_from_daily
from src.data.corporate_actions import adjust_as_of, download_actions
from src.security import redact_secrets

from .snapshot import SnapshotError, dataset_snapshot

FEEDS = ("sip", "iex")
TICKERS = ("NVDA", "AMD", "AVGO", "ARM", "QQQ", "SPY")
BENCHMARK = "SPY"
# Calendar days asked for each timeframe. Weekly bars come from the daily ones.
HISTORY = {"1Day": 1100, "4Hour": 365, "1Hour": 160}
MAX_AGE = pd.Timedelta(minutes=15)
REASONS = {"feed_not_permitted": "El plan de Alpaca no permite este feed.",
           "unauthorized": "Alpaca rechazó las claves del archivo .env.",
           "forbidden": "Alpaca denegó el acceso.", "rate_limited": "Se alcanzó el límite de consultas de Alpaca."}


@dataclass(frozen=True)
class Download:
    """RAW datasets of one asset and its benchmark, with their actions."""
    asset: dict[str, BarDataset]
    benchmark: dict[str, BarDataset] | None
    actions: pd.DataFrame
    ingested_at: pd.Timestamp


def may_have_changed(since: pd.Timestamp, now: pd.Timestamp) -> bool:
    """Whether a bar could have been published after ``since``: never at night or on a weekend."""
    days = mc.sessions(since.tz_convert(mc.NY).date(), now.tz_convert(mc.NY).date())
    # The daily bar is final one minute after the delay that follows the post-market.
    margin = SIP_DELAY + pd.Timedelta(minutes=1)
    return any(opened < now and since < closed + margin for opened, closed in (mc.session_bounds(day, "extended") for day in days))


def missing_keys() -> bool:
    try:
        _settings()
    except ValueError:
        return True
    return False


def _datasets(symbol: str, feed: str, now: pd.Timestamp) -> dict[str, BarDataset]:
    out, raw = {}, {}
    for timeframe, days in HISTORY.items():
        source = "1Day" if timeframe == "1Day" else "15Min"
        # New York midnight: a window that starts inside a session would cut its first bar.
        start = (now.tz_convert("America/New_York") - pd.Timedelta(days=days)).normalize().tz_convert("UTC")
        if source not in raw:  # the longest 15Min window comes first and serves both
            raw[source] = download_raw_bars(symbol, start, now, source, feed)
        out[timeframe] = build_dataset(raw[source], symbol=symbol, start=start, end=raw[source].attrs["end"], timeframe=timeframe,
                                       feed=feed, adjustment="raw", ingested_at=now)
    return out


def download(ticker: str, feed: str, now: pd.Timestamp) -> Download:
    asset = _datasets(ticker, feed, now)
    benchmark = None if ticker == BENCHMARK else _datasets(BENCHMARK, feed, now)
    first = (now - pd.Timedelta(days=max(HISTORY.values()) + 1)).date()
    actions = download_actions(sorted({ticker, BENCHMARK}), first, now.date())
    return Download(asset, benchmark, actions, now)


def market_snapshot(data: Download, timeframe: str, as_of: pd.Timestamp | None = None) -> dict:
    """Runs in a worker process: adjust at ``as_of`` and hand over to the engine."""
    stamp = data.ingested_at if as_of is None else as_of
    if stamp > data.ingested_at:
        raise SnapshotError("as_of_out_of_range", f"Los datos se descargaron el {data.ingested_at.isoformat()}.", 422)

    def adjusted(datasets: dict[str, BarDataset]) -> dict[str, BarDataset]:
        out = {name: adjust_as_of(dataset, data.actions, stamp) for name, dataset in datasets.items()}
        return {**out, "1Week": weekly_from_daily(out["1Day"])}

    try:
        asset = {name: dataset for name, dataset in adjusted(data.asset).items() if name == timeframe or len(dataset.bars)}
        if asset[timeframe].bars.empty:
            raise SnapshotError("insufficient_history", "No hay barras publicadas en esa fecha.", 422)
        benchmark = None if data.benchmark is None else adjusted(data.benchmark)[timeframe]
        return dataset_snapshot(asset, timeframe, as_of=stamp, actions=data.actions, benchmark=benchmark)
    except ValueError as error:  # the data contract refuses what it cannot represent
        raise SnapshotError("data_unusable", redact_secrets(str(error)), 422) from None


class MarketData:
    """Downloads kept while they are recent or no market has opened since."""

    def __init__(self, fetch=download, clock=lambda: pd.Timestamp.now(tz="UTC"), size: int = 6):
        self._fetch, self._clock, self._size = fetch, clock, size
        self._kept: OrderedDict[tuple[str, str], Download] = OrderedDict()
        self._locks: dict[tuple[str, str], Lock] = {}
        self._lock = Lock()

    def get(self, ticker: str, feed: str, as_of: pd.Timestamp | None = None) -> Download:
        """The kept download, or a new one if it is old or ends before an ``as_of`` already past."""
        key = (ticker, feed)
        with self._lock:
            lock = self._locks.setdefault(key, Lock())
        with lock:
            now = self._clock()
            kept = self._kept.get(key)
            covers = kept is not None and (as_of is None or as_of <= kept.ingested_at or as_of > now)
            if covers and (now - kept.ingested_at < MAX_AGE or not may_have_changed(kept.ingested_at, now)):
                return kept
            try:
                fresh = self._fetch(ticker, feed, now)
            except AlpacaAccessError as error:
                raise SnapshotError(f"provider_{error.reason}", REASONS.get(error.reason, redact_secrets(str(error))), 502) from None
            except ValueError as error:
                raise SnapshotError("data_unusable", redact_secrets(str(error)), 422) from None
            with self._lock:
                self._kept[key] = fresh
                self._kept.move_to_end(key)
                while len(self._kept) > self._size:
                    self._kept.popitem(last=False)
            return fresh
