"""Fully future forecast targets and input guards (issue #14, AC-06).

``future_variance`` contains only returns after the decision bar. It is a
different object from RV20(t+1), where 19 of the 20 squared returns are already
known at the decision; ``rv20_next`` keeps that target, separately.
All returns are log returns in decimal units; variances are their squares.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

# A daily log move of this size is closer to a 2:1 split than to a price change
# in liquid US stocks. 3:2 splits (0.41) are not caught: this guard does not
# replace corporate-action data (issue #12).
SPLIT_LOG_MOVE = 0.64


def _future_sum(values: pd.Series, horizon: int) -> pd.Series:
    if horizon < 1:
        raise ValueError("horizon must be >= 1")
    return values.rolling(horizon, min_periods=horizon).sum().shift(-horizon)


def future_variance(returns: pd.Series, horizon: int) -> pd.Series:
    """V(t,h) = sum of r(t+j)^2, j=1..h. NaN while the label is immature."""
    return _future_sum(returns.pow(2), horizon).rename(f"V{horizon}")


def future_return(returns: pd.Series, horizon: int) -> pd.Series:
    """R(t,h) = sum of r(t+j), j=1..h. NaN while the label is immature."""
    return _future_sum(returns, horizon).rename(f"R{horizon}")


def rv20_next(returns: pd.Series) -> pd.DataFrame:
    """RV20(t+1) and the part of its variance already known at t."""
    known = returns.pow(2).rolling(19, min_periods=19).sum()
    return pd.DataFrame({"known_variance": known,
                         "target_variance": known + returns.pow(2).shift(-1)})


def suspected_splits(returns: pd.Series, limit: float = SPLIT_LOG_MOVE) -> pd.Series:
    """Returns large enough to look like an unadjusted split."""
    return returns.loc[returns.abs() > limit]


def daily_log_returns(close: pd.Series, limit: float = SPLIT_LOG_MOVE) -> pd.Series:
    """Validated log returns; fails closed on bad prices or likely raw splits."""
    if not isinstance(close.index, pd.DatetimeIndex) or not close.index.is_monotonic_increasing \
            or not close.index.is_unique:
        raise ValueError("close needs a sorted unique DatetimeIndex")
    if not (np.isfinite(close).all() and close.gt(0).all()):
        raise ValueError("close must be finite and positive")
    returns = np.log(close).diff().iloc[1:].rename("log_return")
    jumps = suspected_splits(returns, limit)
    if len(jumps):
        listed = ", ".join(f"{t.date()} ({v:+.2f})" for t, v in jumps.items())
        raise ValueError(f"suspected unadjusted split, check the price adjustment: {listed}")
    return returns


def check_adjusted(data: dict[str, pd.DataFrame]) -> None:
    """Stop before any fit if a daily series (``timestamp``, ``close``) looks unadjusted."""
    for asset, frame in data.items():
        try:
            daily_log_returns(frame.set_index("timestamp").close)
        except ValueError as error:
            raise ValueError(f"{asset}: {error}") from None
