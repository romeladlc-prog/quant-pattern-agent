"""Deterministic synthetic market used by the viewer. Not market data.

One 15-minute random walk per symbol feeds every timeframe through the real
``normalize_bars``, so timeframes agree with each other and sessions follow
New York time, DST included. The calendar is every weekday: holidays and early
closes are not modelled (#11). Tickers NVDA and AMD are labels only.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd

from src.data.alpaca_client import normalize_bars
from src.patterns.evidence import bar_close_times

NY = "America/New_York"
TICKERS = {"NVDA": (120.0, 11), "AMD": (75.0, 23)}
BENCHMARK = ("SYN_BENCH", 100.0, 5)
VERSION = "synthetic-1"
START, SESSIONS_COUNT = "2022-01-03", 700
INTRADAY_SESSIONS = 110  # 1Hour history is shorter, like a real intraday request
# Availability rule agreed with the data front (#11): an intraday bar is final at its
# close, a daily or weekly bar only when the post-market ends, plus the feed delay.
PUBLISH_DELAY = pd.Timedelta(minutes=15)
DAILY_FINAL = pd.Timedelta(hours=20)
SLOTS = 26  # 15-minute bars in 09:30-16:00


@dataclass(frozen=True)
class Inputs:
    """Engine inputs for one symbol, already truncated to ``as_of``."""
    bars: dict[str, pd.DataFrame]
    benchmark: dict[str, pd.DataFrame]


def _sessions() -> pd.DatetimeIndex:
    return pd.bdate_range(START, periods=SESSIONS_COUNT).tz_localize(NY)


def last_available_at() -> pd.Timestamp:
    """The latest instant the fixtures can answer for."""
    return (_sessions()[-1] + DAILY_FINAL).tz_convert("UTC") + PUBLISH_DELAY


@lru_cache(maxsize=8)
def _quarter_hours(symbol: str, price: float, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    days = _sessions()
    n = len(days)*SLOTS
    day = np.repeat(np.arange(len(days)), SLOTS)
    slot = np.tile(np.arange(SLOTS), len(days))
    daily_vol = np.where((day//90) % 2 == 0, 0.012, 0.026)
    step = daily_vol/np.sqrt(SLOTS)*rng.standard_normal(n) + np.sin(day/45)*0.0016/SLOTS
    step[slot == 0] += (daily_vol*0.35*rng.standard_normal(n))[slot == 0]  # overnight gap
    close = price*np.exp(np.cumsum(step))
    previous = np.r_[price, close[:-1]]
    opened = np.where(slot == 0, close*np.exp(-step*0.2), previous)
    wick = np.abs(daily_vol/np.sqrt(SLOTS)*0.6*rng.standard_normal(n))*close
    # Wall-clock arithmetic: 09:30 must stay 09:30 on both sides of a DST change.
    wall = pd.DatetimeIndex(days.tz_localize(None).to_numpy()[day]
                            + (np.timedelta64(570, "m") + slot*np.timedelta64(15, "m")))
    smile = 1 + 1.2*((slot-12.5)/12.5)**2
    return pd.DataFrame({"timestamp": wall.tz_localize(NY).tz_convert("UTC"), "open": opened,
                         "high": np.maximum(opened, close)+wick, "low": np.minimum(opened, close)-wick,
                         "close": close, "volume": np.round(4e4*smile*rng.lognormal(0, .35, n))})


def _raw(frame: pd.DataFrame, symbol: str) -> pd.DataFrame:
    return frame.assign(symbol=symbol).set_index(["symbol", "timestamp"])


def _daily(quarters: pd.DataFrame) -> pd.DataFrame:
    """Full sessions only, labelled at New York midnight like Alpaca 1Day bars."""
    label = quarters.timestamp.dt.tz_convert(NY).dt.normalize().dt.tz_convert("UTC")
    grouped = quarters.groupby(label)
    daily = grouped.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"),
                        close=("close", "last"), volume=("volume", "sum"))
    return daily.loc[grouped.size() == SLOTS].rename_axis("timestamp").reset_index()


def _publish(bars: pd.DataFrame, timeframe: str, as_of: pd.Timestamp) -> pd.DataFrame:
    """Stamp ``available_at`` and drop what was not published by ``as_of``."""
    closes = bar_close_times(bars, timeframe)
    if timeframe in ("1Day", "1Week"):
        closes = pd.Series([(c.tz_convert(NY).normalize() + DAILY_FINAL).tz_convert("UTC") for c in closes],
                           dtype="datetime64[ns, UTC]")
    bars = bars.assign(available_at=(closes + PUBLISH_DELAY).to_numpy())
    bars["available_at"] = pd.to_datetime(bars.available_at, utc=True)
    return bars.loc[bars.available_at <= as_of].reset_index(drop=True)


def _timeframes(symbol: str, price: float, seed: int, as_of: pd.Timestamp) -> dict[str, pd.DataFrame]:
    quarters = _quarter_hours(symbol, price, seed)
    published = as_of - PUBLISH_DELAY
    quarters = quarters.loc[quarters.timestamp + pd.Timedelta(minutes=15) <= published]
    start = _sessions()[0]
    if quarters.empty:
        return {}
    daily = _publish(_daily(quarters), "1Day", as_of)
    intraday_start = _sessions()[-INTRADAY_SESSIONS]
    hourly = quarters.loc[quarters.timestamp >= intraday_start]
    out = {"4Hour": normalize_bars(_raw(quarters, symbol), start, published, "4Hour")}
    if not hourly.empty:
        out["1Hour"] = normalize_bars(_raw(hourly, symbol), intraday_start, published, "1Hour")
    if not daily.empty:
        raw = _raw(daily.drop(columns="available_at"), symbol)
        # Weeks close with their last *published* day: ``_weekly`` only compares ``end`` with Friday
        # 16:00, so passing the clock would call Monday-Thursday a full week on Friday evening.
        covered = daily.timestamp.iloc[-1] + pd.Timedelta(hours=23)
        out["1Day"] = normalize_bars(raw, start, covered, "1Day")
        out["1Week"] = normalize_bars(raw, start, covered, "1Week")
    return {timeframe: _publish(bars, timeframe, as_of) for timeframe, bars in out.items()}


def load(ticker: str, as_of: pd.Timestamp) -> Inputs:
    price, seed = TICKERS[ticker]
    return Inputs(_timeframes(ticker, price, seed, as_of), _timeframes(*BENCHMARK, as_of))
