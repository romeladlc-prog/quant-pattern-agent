"""Point-in-time bar contract (issue #11).

Per bar (``BAR_COLUMNS``), all times UTC:
* ``timestamp``: provider label; ``open_time``/``close_time``: market interval;
* ``available_at``: earliest instant the final bar may be used, never null;
* ``availability_basis``: ``reconstructed`` (close + documented delay, for history
  whose arrival nobody recorded) or ``observed`` (bounded by our own ingestion);
* ``is_complete``: final, every source slot present and full nominal length;
* ``quality_flag``: why a bar is or is not complete (``QUALITY_FLAGS``).

Per dataset (``BarMeta``): identity, feed, adjustment, ``ingested_at`` and hashes.
``ingested_at`` is recorded, never used to back-date or invent availability.

Alpaca documents that extended-hours trades still update a daily bar's volume, so a
daily or weekly bar is final only after post-market, not at 16:00 ET:
https://docs.alpaca.markets/us/docs/market-data-faq
"""
from __future__ import annotations

import hashlib
from dataclasses import asdict, dataclass, replace
from datetime import timedelta
from typing import Sequence

import numpy as np
import pandas as pd

from src.data import market_calendar as mc

OHLCV = ["open", "high", "low", "close", "volume"]
TIMES = ["timestamp", "open_time", "close_time", "available_at"]
BAR_COLUMNS = TIMES + ["availability_basis"] + OHLCV + ["is_complete", "quality_flag"]
QUALITY_FLAGS = ("ok", "short_block", "missing_slots", "missing_sessions",
                 "in_progress", "invalid_ohlcv", "withdrawn")
SOURCE_TIMEFRAME = {("15Min", "regular"): "15Min", ("1Hour", "regular"): "15Min",
                    ("4Hour", "regular"): "15Min", ("15Min", "extended"): "15Min",
                    ("1Hour", "extended"): "1Hour", ("4Hour", "extended"): "1Hour",
                    ("1Day", "regular"): "1Day", ("1Week", "regular"): "1Day"}
LENGTH = {"15Min": pd.Timedelta(minutes=15), "1Hour": pd.Timedelta(hours=1),
          "4Hour": pd.Timedelta(hours=4)}


@dataclass(frozen=True)
class AvailabilityPolicy:
    """Delay between the end of a bar and its first legitimate use.

    ``publication_delay`` is the provider's; ``processing_margin`` is ours and is
    never zero, so availability never equals the close.
    """
    publication_delay: pd.Timedelta
    processing_margin: pd.Timedelta = pd.Timedelta(minutes=1)

    def __post_init__(self):
        if self.publication_delay < pd.Timedelta(0) or self.processing_margin <= pd.Timedelta(0):
            raise ValueError("El retraso no puede ser negativo y el margen debe ser positivo.")

    @property
    def total(self) -> pd.Timedelta:
        return self.publication_delay + self.processing_margin


# Basic plan: IEX is real time, SIP cannot be queried for the latest 15 minutes.
BASIC_POLICIES = {"iex": AvailabilityPolicy(pd.Timedelta(0)),
                  "sip": AvailabilityPolicy(pd.Timedelta(minutes=15))}


@dataclass(frozen=True)
class BarMeta:
    symbol: str
    timeframe: str
    session: str
    feed: str
    adjustment: str
    ingested_at: pd.Timestamp
    start: pd.Timestamp
    end: pd.Timestamp
    source: str = "alpaca"
    currency: str = "USD"
    symbol_asof: str | None = None
    adjustment_asof: pd.Timestamp | None = None
    calendar: str = ""
    missing_sessions: tuple[str, ...] = ()
    content_hash: str = ""
    data_version: str = ""

    def to_dict(self) -> dict:
        return {key: value.isoformat() if isinstance(value, pd.Timestamp) else
                list(value) if isinstance(value, tuple) else value
                for key, value in asdict(self).items()}


@dataclass(frozen=True)
class BarDataset:
    bars: pd.DataFrame
    meta: BarMeta


def utc(value, name: str = "timestamp") -> pd.Timestamp:
    """Aware timestamp in UTC; naive or missing values are rejected, not assumed."""
    stamp = pd.Timestamp(value)
    if stamp is pd.NaT or stamp.tzinfo is None:
        raise ValueError(f"{name} debe tener fecha y zona horaria explícitas.")
    return stamp.tz_convert("UTC")


def seal(bars: pd.DataFrame, meta: BarMeta) -> BarDataset:
    """Fix column order and dtypes, check invariants and stamp the content hash."""
    frame = bars.reindex(columns=BAR_COLUMNS).reset_index(drop=True)
    for column in TIMES:
        frame[column] = pd.to_datetime(frame[column], utc=True).astype("datetime64[ns, UTC]")
    frame[OHLCV] = frame[OHLCV].astype("float64")
    frame["is_complete"] = frame["is_complete"].astype(bool)
    for column in ("availability_basis", "quality_flag"):
        frame[column] = frame[column].astype("str")
    if frame[TIMES].isna().any().any():
        raise ValueError("Contrato incumplido: hay tiempos nulos.")
    if frame.timestamp.duplicated().any() or not frame.timestamp.is_monotonic_increasing:
        raise ValueError("Contrato incumplido: timestamps duplicados o desordenados.")
    if not (frame.open_time.lt(frame.close_time) & frame.close_time.lt(frame.available_at)).all():
        raise ValueError("Contrato incumplido: se exige open_time < close_time < available_at.")
    if not frame.quality_flag.isin(QUALITY_FLAGS).all():
        raise ValueError("Contrato incumplido: quality_flag desconocido.")
    digest = hashlib.sha256("|".join(map(str, (
        meta.source, meta.symbol, meta.timeframe, meta.session, meta.feed, meta.adjustment,
        meta.symbol_asof, meta.adjustment_asof, meta.currency))).encode())
    for column in TIMES:
        digest.update(frame[column].dt.tz_localize(None).to_numpy("datetime64[ns]").astype("<i8").tobytes())
    digest.update(frame[OHLCV].to_numpy("<f8").tobytes())
    digest.update(frame.is_complete.to_numpy("u1").tobytes())
    digest.update("|".join(frame.quality_flag + ":" + frame.availability_basis).encode())
    content = digest.hexdigest()
    return BarDataset(frame, replace(meta, content_hash=content, calendar=mc.calendar_version(),
                                     data_version=f"{meta.feed}-{meta.adjustment}-{content[:12]}"))


def _raw_frame(raw: pd.DataFrame, symbol: str, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    bars = raw.reset_index()
    if bars.empty:
        return pd.DataFrame({"timestamp": pd.Series(dtype="datetime64[ns, UTC]"),
                             **{name: pd.Series(dtype="float64") for name in OHLCV}})
    if "symbol" in bars and set(bars["symbol"]) != {symbol}:
        raise ValueError("RAW contiene símbolos distintos del solicitado.")
    bars["timestamp"] = pd.to_datetime(bars["timestamp"], utc=True)
    if bars.timestamp.duplicated().any():
        raise ValueError("RAW contiene timestamps duplicados.")
    bars = bars.loc[bars.timestamp.ge(start) & bars.timestamp.lt(end), ["timestamp"] + OHLCV]
    return bars.sort_values("timestamp").reset_index(drop=True)


def _valid(bars: pd.DataFrame) -> pd.Series:
    """Row by row: finite, positive prices, non-negative volume and coherent high/low."""
    values = bars[OHLCV].to_numpy(float)
    opened, high, low, close, volume = values.T
    return pd.Series(np.isfinite(values).all(axis=1) & (values[:, :4] > 0).all(axis=1) & (volume >= 0) &
                     (high >= np.maximum(np.maximum(opened, close), low)) &
                     (low <= np.minimum(opened, close)), index=bars.index)


def _assemble(bars: pd.DataFrame, block: pd.Series, times: pd.DataFrame, ingested) -> pd.DataFrame:
    """One contract row per block of consecutive, sorted source bars.

    ``times`` holds the block's times and its completeness flag, in block order. Invalid
    prices and bars not final at download take precedence over that flag.
    """
    grouped = bars.groupby(block, sort=True)
    flag = times["quality_flag"].mask(times["available_at"].gt(ingested), "in_progress")
    flag = flag.mask(~_valid(bars).groupby(block, sort=True).all().to_numpy(), "invalid_ohlcv")
    return times.assign(
        quality_flag=flag, is_complete=flag.eq("ok"), availability_basis="reconstructed",
        open=bars.open[~block.duplicated()].to_numpy(), high=grouped.high.max().to_numpy(),
        low=grouped.low.min().to_numpy(), close=bars.close[~block.duplicated(keep="last")].to_numpy(),
        volume=grouped.volume.sum().to_numpy())


def _intraday(bars, timeframe, session, delay, ingested) -> pd.DataFrame:
    length = LENGTH[timeframe]
    step = LENGTH[SOURCE_TIMEFRAME[timeframe, session]]
    days = bars.timestamp.dt.tz_convert(mc.NY).dt.date
    bounds = {day: mc.session_bounds(day, session) for day in days.unique() if mc.is_session(day)}
    bars, days = bars.loc[days.isin(list(bounds))], days.loc[days.isin(list(bounds))]
    if bars.empty:
        return pd.DataFrame(columns=BAR_COLUMNS)
    opened, closed = (pd.to_datetime(days.map({day: edge[k] for day, edge in bounds.items()}), utc=True)
                      for k in (0, 1))
    inside = bars.timestamp.ge(opened) & bars.timestamp.lt(closed)
    bars, opened, closed = bars.loc[inside], opened.loc[inside], closed.loc[inside]
    if bars.empty:
        return pd.DataFrame(columns=BAR_COLUMNS)
    left = opened + (bars.timestamp - opened) // length * length
    right = (left + length).where(left + length <= closed, closed)
    first = ~left.duplicated()
    times = pd.DataFrame({"timestamp": left[first], "open_time": left[first],
                          "close_time": right[first]}).reset_index(drop=True)
    times["available_at"] = times.close_time + delay
    duration = times.close_time - times.open_time
    on_grid = ((bars.timestamp - left) % step).eq(pd.Timedelta(0)).groupby(left, sort=True)
    full = on_grid.all().to_numpy() & (on_grid.size().to_numpy() == np.ceil(duration / step).to_numpy())
    times["quality_flag"] = np.select([~full, duration.lt(length)], ["missing_slots", "short_block"], "ok")
    return _assemble(bars, left, times, ingested)


def _daily(bars, delay, ingested) -> pd.DataFrame:
    if bars.empty:
        return pd.DataFrame(columns=BAR_COLUMNS)
    days = [mc.bar_session_date(stamp) for stamp in bars.timestamp]
    regular = [mc.session_bounds(day) for day in days]  # raises on a non-session label
    times = pd.DataFrame({"timestamp": bars.timestamp, "open_time": [edge[0] for edge in regular],
                          "close_time": [edge[1] for edge in regular],
                          "available_at": [mc.session_bounds(day, "extended")[1] + delay for day in days],
                          "quality_flag": "ok"})
    return _assemble(bars, bars.timestamp, times, ingested)


def _missing_sessions(days: set, start, end) -> tuple[str, ...]:
    """Sessions whose regular hours lie inside the request but have no bar at all."""
    first, last = start.tz_convert(mc.NY).date(), end.tz_convert(mc.NY).date()
    return tuple(str(day) for day in mc.sessions(first, last)
                 if day not in days and mc.session_bounds(day)[0] >= start
                 and mc.session_bounds(day)[1] <= end)


def build_dataset(raw: pd.DataFrame, *, symbol: str, start, end, timeframe: str, session: str = "regular",
                  feed: str, adjustment: str, ingested_at, symbol_asof: str | None = None,
                  policy: AvailabilityPolicy | None = None) -> BarDataset:
    """Bars of ``timeframe`` from an unmodified provider response in ``[start, end)``.

    ``raw`` must use ``SOURCE_TIMEFRAME[timeframe, session]``. A feed without a known
    delay needs an explicit ``policy``; there is no default for unknown feeds.
    """
    if (timeframe, session) not in SOURCE_TIMEFRAME:
        raise ValueError("Timeframe o sesión no soportado.")
    policy = policy or BASIC_POLICIES.get(feed)
    if policy is None:
        raise ValueError(f"Feed {feed!r} sin política de disponibilidad explícita.")
    first, last, ingested = utc(start, "start"), utc(end, "end"), utc(ingested_at, "ingested_at")
    if first >= last:
        raise ValueError("start debe ser anterior a end.")
    bars = _raw_frame(raw, symbol, first, last)
    if timeframe in ("1Day", "1Week"):
        frame = _daily(bars, policy.total, ingested)
        days = {mc.bar_session_date(stamp) for stamp in bars.timestamp}
    else:
        frame = _intraday(bars, timeframe, session, policy.total, ingested)
        days = set(pd.to_datetime(frame.timestamp, utc=True).dt.tz_convert(mc.NY).dt.date)
    meta = BarMeta(symbol=symbol, timeframe="1Day" if timeframe == "1Week" else timeframe,
                   session=session, feed=feed, adjustment=adjustment, ingested_at=ingested,
                   start=first, end=last, symbol_asof=symbol_asof,
                   missing_sessions=_missing_sessions(days, first, min(last, ingested)))
    dataset = seal(frame, meta)
    return weekly_from_daily(dataset) if timeframe == "1Week" else dataset


def weekly_from_daily(daily: BarDataset) -> BarDataset:
    """Weekly bars from a daily dataset; a holiday week is complete with its real sessions.

    Adjust the daily dataset first: a weekly bar that spans a split mixes two units.
    """
    if daily.meta.timeframe != "1Day":
        raise ValueError("La barra semanal se construye desde 1Day.")
    bars = daily.bars
    days = bars.open_time.dt.tz_convert(mc.NY).dt.date
    if bars.empty:
        return seal(bars, replace(daily.meta, timeframe="1Week"))
    week = days.map(lambda d: d - timedelta(days=d.weekday()))
    records = []
    for monday, window in bars.groupby(week, sort=True):
        expected = mc.sessions(monday, monday + timedelta(days=6))
        present = list(days.loc[window.index])
        delay = window.available_at.iloc[-1] - mc.session_bounds(present[-1], "extended")[1]
        available = mc.session_bounds(expected[-1], "extended")[1] + delay
        flag = ("missing_sessions" if present != expected else
                "ok" if window.is_complete.all() else
                window.quality_flag.loc[~window.is_complete].iloc[0])
        records.append({"timestamp": window.timestamp.iloc[0],
                        "open_time": mc.session_bounds(expected[0])[0],
                        "close_time": mc.session_bounds(expected[-1])[1],
                        "available_at": max(available, window.available_at.max()), "quality_flag": flag})
    frame = _assemble(bars, week, pd.DataFrame(records), daily.meta.ingested_at)
    return seal(frame, replace(daily.meta, timeframe="1Week"))


def usable_at(dataset: BarDataset, decision_at) -> pd.DataFrame:
    """Complete bars whose final value was available at ``decision_at``."""
    bars = dataset.bars
    return bars.loc[bars.is_complete & bars.available_at.le(utc(decision_at, "decision_at"))
                    ].reset_index(drop=True)


def assert_available(frame: pd.DataFrame, decision_at) -> None:
    """Fail closed if any input is missing its availability or was not yet available."""
    if "available_at" not in frame:
        raise ValueError("Falta available_at.")
    stamps = pd.to_datetime(frame.available_at, utc=True)
    if stamps.isna().any():
        raise ValueError("available_at nulo: la observación no es utilizable.")
    if (stamps > utc(decision_at, "decision_at")).any():
        raise ValueError("Fuga temporal: hay insumos con available_at posterior a decision_at.")


def join_asof_available(left: pd.DataFrame, right: pd.DataFrame, *, left_on: str = "decision_at",
                        right_on: str = "available_at") -> pd.DataFrame:
    """Latest ``right`` row available at each decision. Null times raise on both sides."""
    if left[left_on].isna().any() or right[right_on].isna().any():
        raise ValueError("La unión as-of no admite tiempos nulos.")
    left = left.assign(**{left_on: pd.to_datetime(left[left_on], utc=True).dt.as_unit("ns")})
    right = right.assign(**{right_on: pd.to_datetime(right[right_on], utc=True).dt.as_unit("ns")})
    ordered = left.assign(_pos=np.arange(len(left))).sort_values(left_on, kind="mergesort")
    merged = pd.merge_asof(ordered, right.sort_values(right_on, kind="mergesort"), left_on=left_on,
                           right_on=right_on, direction="backward", allow_exact_matches=True)
    return merged.sort_values("_pos").drop(columns="_pos").reset_index(drop=True)


def _identity(meta: BarMeta) -> tuple:
    return (meta.source, meta.symbol, meta.timeframe, meta.session, meta.feed,
            meta.adjustment, meta.symbol_asof, meta.adjustment_asof)


def revision_history(versions: Sequence[BarDataset]) -> pd.DataFrame:
    """All revisions of each bar across downloads of the same series.

    The first final value keeps its reconstructed availability. A later change, a bar
    an earlier download should have contained, or a withdrawal is known only from the
    download that revealed it, so ``available_at`` becomes that ``ingested_at``.
    """
    ordered = sorted(versions, key=lambda v: v.meta.ingested_at)
    if not ordered or any(_identity(v.meta) != _identity(ordered[0].meta) for v in ordered):
        raise ValueError("Las revisiones deben ser de una misma serie, feed y ajuste.")
    history: dict[pd.Timestamp, list[dict]] = {}
    earlier: list[BarMeta] = []
    for version in ordered:
        seen = version.meta.ingested_at
        final = version.bars.loc[version.bars.quality_flag.ne("in_progress")]
        for row in final.to_dict("records"):
            entries = history.setdefault(row["timestamp"], [])
            values = [row[c] for c in OHLCV + ["quality_flag"]]
            if entries and [entries[-1][c] for c in OHLCV + ["quality_flag"]] == values:
                continue
            overdue = any(m.start <= row["timestamp"] and row["close_time"] <= m.end and
                          row["available_at"] <= m.ingested_at for m in earlier)
            if entries or overdue:
                row.update(available_at=max(seen, row["available_at"]), availability_basis="observed")
            entries.append({**row, "revision": len(entries), "ingested_at": seen})
        present = set(version.bars.timestamp)
        for stamp, entries in history.items():
            last = entries[-1]
            if (stamp not in present and last["quality_flag"] != "withdrawn" and
                    version.meta.start <= stamp and last["close_time"] <= version.meta.end):
                entries.append({**last, **{c: np.nan for c in OHLCV}, "available_at": seen,
                                "availability_basis": "observed", "is_complete": False,
                                "quality_flag": "withdrawn", "revision": len(entries),
                                "ingested_at": seen})
        earlier.append(version.meta)
    rows = [entry for stamp in sorted(history) for entry in history[stamp]]
    return pd.DataFrame(rows, columns=BAR_COLUMNS + ["revision", "ingested_at"])


def revisions_as_of(history: pd.DataFrame, decision_at) -> pd.DataFrame:
    """The version of each bar known at ``decision_at``; later corrections stay invisible."""
    known = history.loc[history.available_at.le(utc(decision_at, "decision_at"))]
    latest = known.sort_values(["timestamp", "revision"]).drop_duplicates("timestamp", keep="last")
    return latest.loc[latest.is_complete.astype(bool)].reset_index(drop=True)
