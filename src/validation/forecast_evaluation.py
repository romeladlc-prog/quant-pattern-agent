"""Walk-forward forecast records and paired comparisons by date (issue #14, AC-06).

Primary loss for variance is QLIKE: with a noisy but unbiased variance proxy it
ranks forecasts as the true variance would (Patton, 2011). MAE and RMSE on
sqrt(V) are reported too, but at short horizons they reward forecasts below the
true volatility, so they never decide a comparison here.

Comparisons are paired: both models are scored on the same (asset, date) cells,
averaged across assets within each date, and tested on the date series, because
assets share shocks on the same day.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import time

import numpy as np
import pandas as pd
from scipy import stats
from threadpoolctl import threadpool_limits

from .forecast_models import return_forecasts, variance_forecasts
from .forecast_targets import daily_log_returns, future_return, future_variance, rv20_next

LOSSES = {"variance": ("qlike", "mse_variance", "mae_vol", "se_vol"), "return": ("se", "ae")}


@dataclass(frozen=True)
class ForecastConfig:
    horizons: tuple[int, ...] = (1, 5, 10, 20)
    min_train: int = 252
    step: int = 5
    seed: int = 42
    confidence: float = 0.95
    min_dates: int = 30      # candidate: independent dates needed to report a difference
    evaluation_end: str | None = None  # last date (inclusive) whose labels are opened
    robust: bool = False     # AC-06/2: one-step EGARCH, unusable forecasts replaced

    def __post_init__(self):
        if not self.horizons or min(self.horizons) < 1 or len(set(self.horizons)) != len(self.horizons):
            raise ValueError("horizons must be distinct positive integers")
        if self.min_train < 150 or self.step < 1:
            raise ValueError("min_train>=150 and step>=1 are required")

    def as_dict(self) -> dict:
        return asdict(self)


@threadpool_limits.wrap(limits=1)  # ARCH fits change slightly with the BLAS thread count
def forecast_records(asset: str, close: pd.Series, cfg: ForecastConfig,
                     returns_too: bool = True) -> pd.DataFrame:
    """One row per origin, target, horizon and model. Models refit at every origin."""
    returns = daily_log_returns(close)
    if not len(returns):
        raise ValueError(f"{asset}: no returns")
    end = None  # exclusive: a daily bar is stamped a few hours into its own date
    if cfg.evaluation_end:
        end = pd.Timestamp(cfg.evaluation_end, tz=returns.index.tz) + pd.DateOffset(days=1)
    variance = {h: future_variance(returns, h) for h in cfg.horizons}
    future = {h: future_return(returns, h) for h in cfg.horizons}
    rv = rv20_next(returns)
    rows = []
    for t in range(cfg.min_train - 1, len(returns) - min(cfg.horizons), cfg.step):
        known = returns.iloc[:t+1]
        base = {"asset": asset, "origin": returns.index[t], "train_rows": t+1}
        horizons = [h for h in cfg.horizons if t + h < len(returns)
                    and (end is None or returns.index[t+h] < end)]
        if not horizons:
            continue
        started = time.perf_counter()
        # Horizon 1 is always needed for RV20(t+1); all horizons share one fit.
        models = variance_forecasts(known, sorted({1, *horizons}), cfg.seed, robust=cfg.robust)
        base["seconds_all_models"] = time.perf_counter() - started
        for name, entry in models.items():
            for h in (h for h in horizons if h in entry["values"]):
                rows.append({**base, "target": "variance", "horizon": h, "model": name,
                             "label_end": returns.index[t+h], "forecast": entry["values"][h],
                             "actual": variance[h].iloc[t],
                             "status": "fallback" if h in entry.get("replaced", ()) else entry["status"],
                             "note": entry["note"]})
        if 1 in horizons:
            share, target = rv.known_variance.iloc[t], rv.target_variance.iloc[t]
            nexts = {**{k: v["values"][1] for k, v in models.items()}, "known_part_only": 0.0}
            for name, value in nexts.items():
                rows.append({**base, "target": "rv20_next", "horizon": 1, "model": name,
                             "label_end": returns.index[t+1], "forecast": share + value,
                             "actual": target, "status": models[name]["status"] if name in models
                             else "ok", "note": f"known_share={share/target:.4f}" if target else ""})
        if returns_too:
            prices = close.loc[:returns.index[t]]
            for name, entry in return_forecasts(known, prices, horizons).items():
                for h in horizons:
                    value, status = entry["values"][h], entry["status"]
                    if cfg.robust and not np.isfinite(value):  # keep the date: predict the reference
                        value, status = 0.0, "fallback"
                    rows.append({**base, "target": "return", "horizon": h, "model": name,
                                 "label_end": returns.index[t+h], "forecast": value,
                                 "actual": future[h].iloc[t], "status": status,
                                 "note": entry["note"]})
    return pd.DataFrame(rows)


def add_losses(records: pd.DataFrame) -> pd.DataFrame:
    """Per-row losses. QLIKE = V/F + ln F: finite when V=0, same differences."""
    out = records.copy()
    is_var = out.target.ne("return")
    f, v = out.forecast.where(is_var), out.actual.where(is_var)
    f = f.where(f > 0)
    out["qlike"] = v/f + np.log(f)
    out["mse_variance"] = (v - f)**2
    out["mae_vol"] = (np.sqrt(v) - np.sqrt(f)).abs()
    out["se_vol"] = (np.sqrt(v) - np.sqrt(f))**2
    error = (out.forecast - out.actual).where(~is_var)
    out["se"], out["ae"] = error**2, error.abs()
    return out


def score_table(losses: pd.DataFrame) -> pd.DataFrame:
    """Coverage and scores on cells where every model has a forecast."""
    rows = []
    for (target, h), group in losses.groupby(["target", "horizon"]):
        ok = group.pivot(index=["asset", "origin"], columns="model", values="forecast").notna()
        common = ok.index[ok.all(axis=1)]
        for model, frame in group.groupby("model"):
            cells = frame.set_index(["asset", "origin"])
            part = cells.loc[cells.index.isin(common)]
            row = {"target": target, "horizon": h, "model": model, "cells": len(frame),
                   "forecasts": int(frame.forecast.notna().sum()), "common_cells": len(part),
                   "flagged": int(frame.status.ne("ok").sum())}
            if target == "return":
                row |= {"rmse": np.sqrt(part.se.mean()), "mae": part.ae.mean(),
                        "bias": (part.forecast - part.actual).mean()}
            else:
                row |= {"qlike": part.qlike.mean(), "rmse_vol": np.sqrt(part.se_vol.mean()),
                        "mae_vol": part.mae_vol.mean(),
                        "actual_over_forecast": part.actual.sum()/part.forecast.sum()}
            rows.append(row)
    return pd.DataFrame(rows)


def mean_test(diff: np.ndarray, confidence: float = 0.95) -> dict[str, float]:
    """Mean of a serially dependent series, its interval and two-sided p-value.

    Equal-weighted cosine long-run variance with t critical values (Lazarus,
    Lewis, Stock and Watson, 2018). With about 100 dates and overlapping labels
    it rejects true equality far less often than Newey-West or a block bootstrap.
    Strongly skewed differences still reject 7-8% of the time instead of 5%.
    """
    d = np.asarray(diff, float)
    n = len(d)
    out = {"mean_diff": float(d.mean()) if n else np.nan, "se": np.nan, "ci_low": np.nan,
           "ci_high": np.nan, "p_value": np.nan, "skewness": np.nan}
    if n < 10:
        return out
    if np.ptp(d) > 0:
        out["skewness"] = float(stats.skew(d))
    terms = max(2, int(0.4*n**(2/3)))
    phase = np.pi*np.outer(np.arange(1, terms+1), np.arange(n) + 0.5)/n
    projections = np.sqrt(2/n)*np.cos(phase) @ (d - d.mean())
    se = float(np.sqrt(projections @ projections/terms/n))
    if se <= 1e-15*max(1.0, abs(out["mean_diff"])):
        return out  # identical forecasts: nothing to test
    half = stats.t.ppf((1+confidence)/2, terms)*se
    return out | {"se": se, "ci_low": out["mean_diff"]-half, "ci_high": out["mean_diff"]+half,
                  "p_value": float(2*stats.t.sf(abs(out["mean_diff"])/se, terms))}


def holm(p_values: pd.Series) -> pd.Series:
    """Holm step-down adjustment; NaN stays NaN and is not counted."""
    valid = p_values.dropna().sort_values()
    m = len(valid)
    adjusted = np.minimum(np.maximum.accumulate(valid.to_numpy()*(m - np.arange(m))), 1)
    return pd.Series(adjusted, index=valid.index).reindex(p_values.index)


def paired_comparison(losses: pd.DataFrame, cfg: ForecastConfig, target: str, reference: str,
                      loss: str) -> pd.DataFrame:
    """Each model against ``reference``; negative differences favour the model.

    ``asset`` = "ALL" averages the assets present on each date. Dates where the
    set of assets differs are dropped, so the average never changes universe.
    Overlapping labels reduce ``independent_dates``. The Holm
    family is every model and horizon of one (target, reference, loss, scope).
    """
    data = losses.loc[losses.target.eq(target)]
    rows = []
    for h, group in data.groupby("horizon"):
        wide = group.pivot(index=["origin", "asset"], columns="model", values=loss)
        if reference not in wide:
            raise ValueError(f"unknown reference: {reference}")
        for model in wide.columns.drop(reference):
            cells = (wide[model] - wide[reference]).dropna().unstack("asset")
            series = {"ALL": cells.dropna().mean(axis=1)}
            if cells.shape[1] > 1:
                series |= {a: cells[a].dropna() for a in cells}
            for scope, d in series.items():
                n = len(d)
                overlap = int(np.ceil(h/cfg.step))
                rows.append({"target": target, "horizon": h, "loss": loss, "scope": scope,
                             "model": model, "reference": reference, "dates": n,
                             "independent_dates": int(np.ceil(n/overlap)),
                             "cells": int(cells.dropna().size if scope == "ALL" else n),
                             **mean_test(d.to_numpy(), cfg.confidence)})
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    out["p_holm"] = out.groupby(out.scope.eq("ALL").map({True: "ALL", False: "assets"}),
                                group_keys=False).p_value.apply(holm)
    enough = out.independent_dates.ge(cfg.min_dates)
    clear = out.p_holm.lt(1 - cfg.confidence)
    out["reading"] = np.select(
        [~enough, clear & out.mean_diff.lt(0), clear & out.mean_diff.gt(0)],
        ["insufficient_sample", "lower_loss", "higher_loss"], "no_clear_difference")
    return out
