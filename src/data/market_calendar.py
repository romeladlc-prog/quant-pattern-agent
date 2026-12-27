"""US equity sessions from exchange_calendars (XNYS): holidays, early closes and DST.

NYSE and Nasdaq share full holidays and 13:00 ET early closes. Dates outside the
loaded range raise instead of guessing. The calendar is today's knowledge of past
sessions: an unscheduled closure (2025-01-09) was not known months in advance.
"""
from __future__ import annotations

from datetime import date, datetime, time
from functools import lru_cache

import exchange_calendars as xcals
import pandas as pd

NY = "America/New_York"
CALENDAR = "XNYS"
FIRST_DATE = "2000-01-03"
PREMARKET_OPEN = time(4)
REGULAR_CLOSE = time(16)
POSTMARKET_CLOSE = time(20)
EARLY_POSTMARKET_CLOSE = time(17)


@lru_cache(maxsize=1)
def _schedule() -> pd.DataFrame:
    frame = xcals.get_calendar(CALENDAR, start=FIRST_DATE).schedule[["open", "close"]].copy()
    frame.index = frame.index.date
    return frame


def calendar_version() -> str:
    return f"{CALENDAR}/exchange_calendars-{xcals.__version__}"


def _check(day: date) -> None:
    days = _schedule().index
    if not days[0] <= day <= days[-1]:
        raise ValueError(f"{day} fuera del calendario cargado [{days[0]}, {days[-1]}].")


def is_session(day: date) -> bool:
    _check(day)
    return day in _schedule().index


def sessions(first: date, last: date) -> list[date]:
    """Trading sessions in the inclusive range."""
    _check(first)
    _check(last)
    days = _schedule().index
    return list(days[(days >= first) & (days <= last)])


def is_early_close(day: date) -> bool:
    return _row(day)["close"].tz_convert(NY).time() < REGULAR_CLOSE


def _row(day: date) -> pd.Series:
    if not is_session(day):
        raise ValueError(f"{day} no es sesión de {CALENDAR}.")
    return _schedule().loc[day]


def _at(day: date, clock: time) -> pd.Timestamp:
    return pd.Timestamp(datetime.combine(day, clock), tz=NY).tz_convert("UTC")


def session_bounds(day: date, session: str = "regular") -> tuple[pd.Timestamp, pd.Timestamp]:
    """UTC open and close; ``extended`` runs 04:00-20:00 ET (17:00 on early closes)."""
    row = _row(day)
    if session == "regular":
        return row["open"], row["close"]
    if session == "extended":
        return _at(day, PREMARKET_OPEN), _at(
            day, EARLY_POSTMARKET_CLOSE if is_early_close(day) else POSTMARKET_CLOSE)
    raise ValueError("Sesión no soportada.")


def bar_session_date(stamp: pd.Timestamp) -> date:
    """Session of a daily label; accepts New York-midnight and UTC-midnight labels."""
    return (stamp + pd.Timedelta(hours=12)).tz_convert(NY).date()
