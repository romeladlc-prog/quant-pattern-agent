"""Synthetic RAW responses in Alpaca's shape. Prices are invented."""
import numpy as np
import pandas as pd

from src.data import market_calendar as mc
from src.data.bar_contract import build_dataset

LATE = pd.Timestamp("2026-06-01T00:00Z")


def raw_frame(stamps, close, symbol="T", volume=1000.):
    close = np.asarray(close, float)
    index = pd.MultiIndex.from_product([[symbol], pd.DatetimeIndex(stamps).as_unit("ns")], names=["symbol", "timestamp"])
    return pd.DataFrame({"open": close, "high": close*1.01, "low": close*.99, "close": close,
                         "volume": np.full(len(close), float(volume)), "trade_count": 10., "vwap": close}, index=index)


def daily_raw(first, last, close=None, symbol="T", skip=()):
    days = [d for d in mc.sessions(pd.Timestamp(first).date(), pd.Timestamp(last).date()) if str(d) not in skip]
    stamps = pd.DatetimeIndex([pd.Timestamp(d, tz=mc.NY) for d in days]).tz_convert("UTC")
    return raw_frame(stamps, np.arange(1, len(days)+1)*1. if close is None else close, symbol)


def quarter_hours(day, first="09:30", last="16:00"):
    stamps = pd.date_range(f"{day} {first}", f"{day} {last}", freq="15min", inclusive="left", tz=mc.NY)
    return raw_frame(stamps.tz_convert("UTC"), 100+np.arange(len(stamps)))


def dataset(raw, start, end, timeframe="1Day", ingested_at=LATE, feed="sip", **kwargs):
    kwargs = {"symbol": "T", "adjustment": "raw", **kwargs}
    return build_dataset(raw, start=pd.Timestamp(start, tz=mc.NY), end=pd.Timestamp(end, tz=mc.NY),
                         timeframe=timeframe, feed=feed, ingested_at=ingested_at, **kwargs)
