"""Alpaca RAW responses and UTC-normalized US equity bars."""
from __future__ import annotations

import os
import time as clock
from collections import deque
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Union

import pandas as pd
from alpaca.common.exceptions import APIError
from alpaca.data.enums import Adjustment, DataFeed
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockBarsRequest
from alpaca.data.timeframe import TimeFrame, TimeFrameUnit
from dotenv import load_dotenv

from src.data import market_calendar as mc
from src.data.bar_contract import (BASIC_POLICIES, SOURCE_TIMEFRAME, AvailabilityPolicy,
                                   BarDataset, build_dataset)
from src.security import redact_secrets

DateLike = Union[str, date, datetime, pd.Timestamp]
SUPPORTED_TIMEFRAMES = {"15Min", "1Hour", "4Hour", "1Day", "1Week"}
SESSIONS = {"regular", "extended"}
NY = "America/New_York"
COLUMNS = ["timestamp", "open", "high", "low", "close", "volume"]
WEEKLY_COLUMNS = COLUMNS + ["source_last_timestamp", "source_last_session_close", "is_complete"]
DEFAULT_FEED = "sip"
ADJUSTMENTS = {item.value for item in Adjustment}
# Basic plan (docs.alpaca.markets/us/docs/about-market-data-api): 200 historical calls
# per minute and no SIP for the latest 15 minutes. Both keep a safety margin.
CALLS_PER_MINUTE = 180
SIP_DELAY = pd.Timedelta(minutes=16)


class AlpacaAccessError(RuntimeError):
    """Failed request with a machine-readable ``reason``; the feed is never substituted."""

    def __init__(self, message: str, reason: str, status: int | None):
        super().__init__(message)
        self.reason, self.status = reason, status


class RateLimiter:
    """Sliding one-minute window shared by every request of this process."""

    def __init__(self, calls: int = CALLS_PER_MINUTE, now=clock.monotonic, sleep=clock.sleep):
        self.calls, self.now, self.sleep = calls, now, sleep
        self.sent: deque[float] = deque()
        self.total = 0

    def wait(self) -> None:
        while self.sent and self.now() - self.sent[0] >= 60:
            self.sent.popleft()
        if len(self.sent) >= self.calls:
            self.sleep(60 - (self.now() - self.sent[0]))
            self.sent.popleft()
        self.sent.append(self.now())
        self.total += 1


LIMITER = RateLimiter()


def throttled(client):
    """Count and pace every HTTP call, pages included; retry 429 past a full window."""
    if hasattr(client, "_one_request"):
        send = client._one_request

        def paced(*args, **kwargs):
            LIMITER.wait()
            return send(*args, **kwargs)
        client._one_request = paced
        client._retry, client._retry_wait = 5, 15
    return client


def access_error(error: Exception, context: str) -> AlpacaAccessError:
    try:
        status = error.status_code if isinstance(error, APIError) else None
    except AttributeError:
        status = None
    text = redact_secrets(str(error))
    reason = ("feed_not_permitted" if status == 403 and "subscription" in text.lower() else
              "forbidden" if status == 403 else "unauthorized" if status == 401 else
              "rate_limited" if status == 429 else "other")
    return AlpacaAccessError(f"{context}: {text}", reason, status)


def _as_utc(value: DateLike, name: str) -> pd.Timestamp:
    try:
        stamp = pd.Timestamp(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{name} no es una fecha válida: {value!r}") from error
    return stamp.tz_localize("UTC") if stamp.tzinfo is None else stamp.tz_convert("UTC")


def _bounds(start: DateLike, end: DateLike) -> tuple[pd.Timestamp, pd.Timestamp]:
    first, last = _as_utc(start, "start"), _as_utc(end, "end")
    if first >= last:
        raise ValueError("La fecha inicial debe ser anterior a la fecha final.")
    return first, last


def _settings() -> tuple[str, str]:
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    names = ("ALPACA_API_KEY", "ALPACA_SECRET_KEY", "ALPACA_BASE_URL")
    values = [os.getenv(name, "").strip() for name in names]
    missing = [name for name, value in zip(names, values) if not value]
    if missing:
        raise ValueError("Faltan variables de entorno requeridas: " + ", ".join(missing))
    return values[0], values[1]


def data_feed(value: str | None = None) -> str:
    """Single feed setting: explicit value, else ALPACA_DATA_FEED, else SIP.

    SIP is the default for historical data by the owner's decision of 2026-12-26: the
    Basic plan serves it free except for the latest minutes, while IEX carries about
    2-5% of the volume. A refused SIP request fails; it never falls back to IEX.
    """
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    name = (value or os.getenv("ALPACA_DATA_FEED", "") or DEFAULT_FEED).strip().lower()
    valid = {feed.value for feed in DataFeed}
    if name not in valid:
        raise ValueError(f"ALPACA_DATA_FEED inválido: {name!r}. Opciones: {sorted(valid)}")
    return name


def _alpaca_timeframe(value: str) -> TimeFrame:
    return {"15Min": TimeFrame(15, TimeFrameUnit.Minute), "1Hour": TimeFrame.Hour,
            "1Day": TimeFrame.Day, "1Week": TimeFrame.Week}[value]


def download_raw_bars(symbol: str, start: DateLike, end: DateLike,
                      timeframe: str = "1Day", feed: str | None = None,
                      adjustment: str = "raw", asof: str | None = None,
                      now: pd.Timestamp | None = None) -> pd.DataFrame:
    """Return Alpaca response.df unchanged, including its index and inclusive end.

    ``attrs`` records feed, adjustment, symbol ``asof``, effective end and
    ``ingested_at``. RAW prices are the default and the API default: splits stay
    visible. ``asof`` only maps ticker changes; it does not make data point-in-time.
    A SIP request is cut to the delay the Basic plan allows.
    """
    if not symbol or not symbol.strip():
        raise ValueError("El símbolo no puede estar vacío.")
    if timeframe not in {"15Min", "1Hour", "1Day", "1Week"}:
        raise ValueError("RAW solo admite 15Min, 1Hour, 1Day o 1Week.")
    if adjustment not in ADJUSTMENTS:
        raise ValueError(f"Ajuste inválido: {adjustment!r}. Opciones: {sorted(ADJUSTMENTS)}")
    first, last = _bounds(start, end)
    key, secret = _settings()
    source = data_feed(feed)
    now = pd.Timestamp.now(tz="UTC") if now is None else _as_utc(now, "now")
    if source == "sip":
        last = min(last, now - SIP_DELAY)
        if first >= last:
            raise ValueError("SIP Basic no permite consultar los últimos 15 minutos.")
    request = StockBarsRequest(symbol_or_symbols=symbol.strip().upper(),
                               timeframe=_alpaca_timeframe(timeframe),
                               start=first.to_pydatetime(), end=last.to_pydatetime(),
                               feed=DataFeed(source), adjustment=Adjustment(adjustment), asof=asof)
    try:
        raw = throttled(StockHistoricalDataClient(key, secret)).get_stock_bars(request).df
    except Exception as error:
        raise access_error(error, f"No se pudieron descargar datos de Alpaca ({source}) para "
                                  f"{symbol.strip().upper()}") from None
    raw.attrs.update(feed=source, adjustment=adjustment, asof=asof,
                     end=last.isoformat(), ingested_at=now.isoformat())
    return raw


def download_dataset(symbol: str, start: DateLike, end: DateLike, timeframe: str = "1Day",
                     session: str = "regular", feed: str | None = None, adjustment: str = "raw",
                     asof: str | None = None,
                     policy: AvailabilityPolicy | None = None) -> BarDataset:
    """Download bars under the point-in-time contract of ``src.data.bar_contract``."""
    if (timeframe, session) not in SOURCE_TIMEFRAME:
        raise ValueError("Timeframe o sesión no soportado.")
    if policy is None and data_feed(feed) not in BASIC_POLICIES:
        raise ValueError("Este feed necesita una política de disponibilidad explícita.")
    raw = download_raw_bars(symbol, start, end, SOURCE_TIMEFRAME[timeframe, session], feed,
                            adjustment, asof)
    return build_dataset(raw, symbol=symbol.strip().upper(), start=_as_utc(start, "start"),
                         end=raw.attrs["end"], timeframe=timeframe, session=session,
                         feed=raw.attrs["feed"], adjustment=adjustment, symbol_asof=asof,
                         ingested_at=raw.attrs["ingested_at"], policy=policy)


def _frame(raw: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """Copy RAW into a sorted UTC frame with strict [start, end) labels."""
    bars = raw.reset_index().copy()
    if "symbol" in bars:
        bars = bars.drop(columns="symbol")
    if bars.empty:
        return pd.DataFrame({"timestamp": pd.Series(dtype="datetime64[ns, UTC]"),
                             **{name: pd.Series(dtype="float64") for name in COLUMNS[1:]}})
    bars["timestamp"] = pd.to_datetime(bars["timestamp"], utc=True)
    bars = bars.loc[bars["timestamp"].ge(start) & bars["timestamp"].lt(end)]
    return bars.sort_values("timestamp").reset_index(drop=True)


def _session_filter(bars: pd.DataFrame, session: str) -> pd.DataFrame:
    if bars.empty:
        return bars.copy()
    days = bars["timestamp"].dt.tz_convert(NY).dt.date
    bounds = {day: mc.session_bounds(day, session) for day in days.unique() if mc.is_session(day)}
    inside = [day in bounds and bounds[day][0] <= stamp < bounds[day][1]
              for day, stamp in zip(days, bars["timestamp"])]
    return bars.loc[inside].reset_index(drop=True)


def _aggregate(window: pd.DataFrame, timestamp: pd.Timestamp) -> dict:
    return {"timestamp": timestamp, "open": window["open"].iloc[0],
            "high": window["high"].max(), "low": window["low"].min(),
            "close": window["close"].iloc[-1], "volume": window["volume"].sum()}


def _intraday_aggregate(bars: pd.DataFrame, session: str, hours: int) -> pd.DataFrame:
    """Regular uses 15m bars anchored 09:30 ET; extended uses 1h bars at 04:00 ET.

    Regular 4H windows: 09:30-13:30, 13:30-16:00. Extended 4H windows:
    04-08, 08-12, 12-16, 16-20. A missing source slot or an early close makes a
    block partial.
    """
    if bars.empty:
        return pd.DataFrame(columns=COLUMNS + ["is_complete"])
    step = pd.Timedelta(minutes=15 if session == "regular" else 60)
    local = bars["timestamp"].dt.tz_convert(NY)
    records = []
    for day, group in bars.groupby(local.dt.date, sort=True):
        day_open, day_close = (edge.tz_convert(NY) for edge in mc.session_bounds(day, session))
        slots = ((group["timestamp"].dt.tz_convert(NY) - day_open) // pd.Timedelta(hours=hours)).astype(int)
        for slot, window in group.groupby(slots, sort=True):
            left = day_open + slot * pd.Timedelta(hours=hours)
            right = min(left + pd.Timedelta(hours=hours), day_close)
            expected = pd.date_range(left, right, freq=step, inclusive="left").tz_convert("UTC")
            label = left.tz_convert("UTC")
            if label < bars["timestamp"].iloc[0]:
                label = window["timestamp"].iloc[0]
            record = _aggregate(window, label)
            record["is_complete"] = (right - left == pd.Timedelta(hours=hours) and
                list(window["timestamp"]) == list(expected))
            records.append(record)
    return pd.DataFrame(records).sort_values("timestamp").reset_index(drop=True)


def _weekly(bars: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """Aggregate only fully closed 1Day bars by New York trading week.

    is_complete is True only when the request covers the whole week, from Monday
    00:00 ET to the close of its last session, and every session has its bar: a
    Friday that is closed but not yet delivered leaves the week incomplete.
    """
    if bars.empty:
        return pd.DataFrame(columns=WEEKLY_COLUMNS)
    local_dates = bars["timestamp"].dt.tz_convert(NY).dt.date
    closes = local_dates.map(lambda day: pd.Timestamp(datetime.combine(day, time(16)), tz=NY).tz_convert("UTC"))
    bars = bars.loc[closes.le(end)].reset_index(drop=True)
    if bars.empty:
        return pd.DataFrame(columns=WEEKLY_COLUMNS)
    local_dates = bars["timestamp"].dt.tz_convert(NY).dt.date
    monday = local_dates.map(lambda day: day - timedelta(days=day.weekday()))
    records = []
    for week, window in bars.groupby(monday, sort=True):
        record = _aggregate(window, window["timestamp"].iloc[0])
        record["source_last_timestamp"] = window["timestamp"].iloc[-1]
        last_day = window["timestamp"].iloc[-1].tz_convert(NY).date()
        record["source_last_session_close"] = pd.Timestamp(
            datetime.combine(last_day, time(16)), tz=NY).tz_convert("UTC")
        week_open = pd.Timestamp(datetime.combine(week, time(0)), tz=NY).tz_convert("UTC")
        expected = mc.sessions(week, week + timedelta(days=6))
        present = set(window["timestamp"].dt.tz_convert(NY).dt.date)
        record["is_complete"] = bool(start <= week_open and end >= mc.session_bounds(expected[-1])[1]
                                     and present.issuperset(expected))
        records.append(record)
    return pd.DataFrame(records, columns=WEEKLY_COLUMNS).reset_index(drop=True)


def normalize_bars(raw: pd.DataFrame, start: DateLike, end: DateLike,
                   timeframe: str = "1Day", session: str = "regular") -> pd.DataFrame:
    """Create a new analytical frame; never mutate RAW.

    Input source: 1Day for 1Week; 15Min for regular 1Hour/4Hour;
    1Hour for extended 4Hour; otherwise the requested timeframe.
    """
    if timeframe not in SUPPORTED_TIMEFRAMES or session not in SESSIONS:
        raise ValueError("Timeframe o sesión no soportado.")
    if timeframe in {"1Day", "1Week"} and session != "regular":
        raise ValueError("1Day y 1Week solo admiten session='regular'.")
    first, last = _bounds(start, end)
    bars = _frame(raw, first, last)
    if timeframe == "1Week":
        return _weekly(bars, first, last)
    if timeframe == "1Day":
        return bars
    bars = _session_filter(bars, session)
    if timeframe == "15Min" or (timeframe == "1Hour" and session == "extended"):
        return bars
    return _intraday_aggregate(bars, session, 1 if timeframe == "1Hour" else 4)


def download_historical_bars(symbol: str, start: DateLike, end: DateLike,
                             timeframe: str = "1Day", session: str = "regular",
                             feed: str | None = None) -> pd.DataFrame:
    """Download NORMALIZED [start, end) bars; regular is the model default.

    ``feed`` overrides ALPACA_DATA_FEED only for explicit feed comparisons.
    """
    if timeframe not in SUPPORTED_TIMEFRAMES or session not in SESSIONS:
        raise ValueError("Timeframe o sesión no soportado.")
    if timeframe in {"1Day", "1Week"} and session != "regular":
        raise ValueError("1Day y 1Week solo admiten session='regular'.")
    source = ("1Day" if timeframe == "1Week" else
              "15Min" if session == "regular" and timeframe in {"1Hour", "4Hour"} else
              "1Hour" if timeframe == "4Hour" else timeframe)
    raw = download_raw_bars(symbol, start, end, source, feed)
    bars = normalize_bars(raw, start, end, timeframe, session)
    bars.attrs.update({key: raw.attrs.get(key) for key in ("feed", "adjustment")})
    return bars
