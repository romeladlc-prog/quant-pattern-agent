"""Causal h-step forecasts of future variance and return (issue #14, AC-06).

Every function receives only the returns known at the decision bar (the last
row) and returns one forecast per horizon. Slicing happens in the caller, so
no function can see a later row. Variance forecasts target the sum of squared
returns over the next h bars, in decimal units.

The ARCH families and AutoReg are the Phase 4 fits, unchanged.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from src.models.state_space_models import fit_state_specification
from src.models.time_series_models import fit_autoreg
from src.models.volatility_models import fit_arch_families

EWMA_LAMBDA = 0.94  # RiskMetrics daily value, fixed in advance and not tuned
PERSISTENCE_BARS = 20
HAR_BARS = (1, 5, 22)
EGARCH_SIMULATIONS = 2000
ABSURD_LOW, ABSURD_HIGH = 0.01, 10.0  # fixed in protocol AC-06/2 before any result
ARCH_NAMES = ("GARCH", "EGARCH", "GJR-GARCH")
VARIANCE_MODELS = ("hist_mean", "persistence", "EWMA", "HAR", *ARCH_NAMES)
RETURN_MODELS = ("zero", "hist_mean", "AutoReg", "kalman_level", "kalman_trend")


def _entry(values: dict[int, float], status: str = "ok", note: str = "") -> dict:
    return {"values": values, "status": status, "note": note}


def _failed(horizons, note: str) -> dict:
    return _entry({h: np.nan for h in horizons}, "fit_failed", note)


def ewma_variance(returns: pd.Series, lam: float = EWMA_LAMBDA) -> float:
    """Variance for the next bar; normalized weights, so no start-up value."""
    squares = returns.to_numpy()[::-1]**2
    weights = lam**np.arange(len(squares))
    return float(weights @ squares/weights.sum())


def har_forecast(daily_variance: pd.Series, horizon: int, range_filter: bool = True) -> tuple[float, bool]:
    """Direct HAR: mean variance of the next h bars on 1/5/22-bar means.

    ``daily_variance`` can be an intraday realized variance or, as a noisy
    proxy, squared daily returns. Only labels completed by the last row enter
    the regression. A fitted value outside the range of the training target is
    replaced by its mean and reported (second element), unless ``range_filter`` is off.
    """
    x = np.column_stack([np.ones(len(daily_variance))]
                        + [daily_variance.rolling(b, min_periods=b).mean() for b in HAR_BARS])
    y = (daily_variance.rolling(horizon, min_periods=horizon).mean().shift(-horizon)).to_numpy()
    usable = np.isfinite(x).all(axis=1) & np.isfinite(y)
    if usable.sum() < 60:
        raise ValueError("HAR needs at least 60 completed rows")
    beta = np.linalg.lstsq(x[usable], y[usable], rcond=None)[0]
    value, target = float(x[-1] @ beta), y[usable]
    outside = range_filter and not target.min() <= value <= target.max()
    return horizon*(float(target.mean()) if outside else value), outside


def _seeded_shocks(result, seed: int):
    """Standardized shocks of the fitted distribution from a seeded generator.

    ``forecast(random_state=...)`` leaves the simulation draws unseeded, so the
    same input would give different EGARCH forecasts on every run.
    """
    distribution = result.model.distribution
    params = result.params.iloc[len(result.params) - distribution.num_params:].to_numpy()
    generator = np.random.default_rng(seed)
    return lambda size: distribution.ppf(generator.uniform(1e-12, 1 - 1e-12, size), params)


def arch_forecasts(returns: pd.Series, horizons, seed: int = 42, robust: bool = False) -> dict[str, dict]:
    """h-step ARCH variance fitted on ``returns`` only.

    The target uses raw squared returns, so h*mu^2 is added to the conditional
    variance. EGARCH has no closed form beyond one step and uses simulation;
    with ``robust`` it is forecast one step ahead only, in closed form, because its
    expected variance can be infinite beyond that (Student-t errors, Nelson 1991).
    """
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fits = fit_arch_families(returns)
        out = {}
        for name in ARCH_NAMES:
            one_step = robust and name == "EGARCH"
            wanted = [h for h in horizons if h == 1 or not one_step]
            if name not in fits:
                out[name] = _failed(wanted, "no converged fit")
                continue
            fit = fits[name]
            result = fit["result"]
            options = {} if name != "EGARCH" or robust else {
                "method": "simulation", "simulations": EGARCH_SIMULATIONS,
                "rng": _seeded_shocks(result, seed)}
            path = result.forecast(horizon=1 if one_step else max(horizons),
                                   **options).variance.iloc[-1].to_numpy()
            mu = float(result.params["mu"])
            values = {h: float(path[:h].sum() + h*mu**2)/10000 for h in wanted}
            if not all(np.isfinite(v) and v > 0 for v in values.values()):
                out[name] = _failed(wanted, "non-finite forecast")
                continue
            p = result.params
            persistence = float(p["beta[1]"] if name == "EGARCH" else
                                p["alpha[1]"] + p["beta[1]"] + p.get("gamma[1]", 0)/2)
            status = "ok" if persistence < 1 - 1e-6 else "nonstationary"
            out[name] = _entry(values, status, f"{fit['distribution']}; persistence={persistence:.4f}")
    return out


def variance_forecasts(returns: pd.Series, horizons, seed: int = 42,
                       daily_variance: pd.Series | None = None, robust: bool = False) -> dict[str, dict]:
    """All variance forecasts at the last row of ``returns``.

    ``robust`` (protocol AC-06/2) limits EGARCH to one step and leaves the choice
    of what is unusable to ``replace_absurd``, equally for every model.
    """
    squares = returns.pow(2)
    last = squares.iloc[-PERSISTENCE_BARS:].mean()
    next_ewma = ewma_variance(returns)
    out = {"hist_mean": _entry({h: float(h*squares.mean()) for h in horizons}),
           "persistence": _entry({h: float(h*last) for h in horizons}),
           "EWMA": _entry({h: h*next_ewma for h in horizons})}
    proxy = squares if daily_variance is None else daily_variance
    har = {h: har_forecast(proxy, h, range_filter=not robust) for h in horizons}
    outside = [h for h, (_, flag) in har.items() if flag]
    out["HAR"] = _entry({h: v for h, (v, _) in har.items()}, "range_filtered" if outside else "ok",
                        f"horizons={outside}" if outside else "")
    out.update(arch_forecasts(returns, horizons, seed, robust))
    return replace_absurd(out, squares) if robust else out


def replace_absurd(entries: dict[str, dict], squares: pd.Series) -> dict[str, dict]:
    """Replace unusable variance forecasts by the training mean and count them.

    Usable: finite, at least ``ABSURD_LOW`` times the mean and at most
    ``ABSURD_HIGH`` times the maximum of the h-bar variance completed in training.
    The band is wide on purpose: a new volatility record is not absurd. A failed
    fit is replaced too, so failing never removes a hard date from the comparison.
    """
    out = {}
    for name, entry in entries.items():
        values, replaced, notes = {}, [], []
        for h, value in entry["values"].items():
            seen = squares.rolling(h, min_periods=h).sum()
            if not (np.isfinite(value) and ABSURD_LOW*seen.mean() <= value <= ABSURD_HIGH*seen.max()):
                replaced.append(h)
                notes.append(f"replaced {value:.3g} at h={h}")
                value = float(h*squares.mean())
            values[h] = value
        out[name] = {**entry, "values": values, "replaced": replaced,
                     "note": "; ".join(filter(None, [entry["note"], *notes]))}
    return out


def return_forecasts(returns: pd.Series, close: pd.Series, horizons) -> dict[str, dict]:
    """All log-return forecasts at the last row; ``close`` ends at the same bar."""
    if close.index[-1] != returns.index[-1]:
        raise ValueError("close and returns must end at the same bar")
    out = {"zero": _entry({h: 0.0 for h in horizons}),
           "hist_mean": _entry({h: float(h*returns.mean()) for h in horizons})}
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            fit = fit_autoreg(returns, max_lags=10, criterion="bic")
            params, lag = np.asarray(fit["result"].params), fit["lags"]
            path = list(returns.iloc[-lag:])
            for _ in range(max(horizons)):
                path.append(float(params[0] + params[1:] @ np.array(path[-lag:][::-1])))
            steps = np.cumsum(path[lag:])
            out["AutoReg"] = _entry({h: float(steps[h-1]) for h in horizons}, note=f"lags={lag}")
        except (ValueError, RuntimeError, np.linalg.LinAlgError) as error:
            out["AutoReg"] = _failed(horizons, type(error).__name__)
        log_price = np.log(close)*100
        for name, spec in (("kalman_level", "local level"), ("kalman_trend", "local linear trend")):
            try:
                fit = fit_state_specification(log_price, spec)
                state = fit["result"].filtered_state[:, -1]
                slope = state[1] if len(state) > 1 else 0.0
                gap = state[0] - log_price.iloc[-1]
                out[name] = _entry({h: float(gap + h*slope)/100 for h in horizons},
                                   "ok" if fit["converged"] else "not_converged",
                                   "boundary" if fit["boundary"] else "")
            except (ValueError, np.linalg.LinAlgError) as error:
                out[name] = _failed(horizons, type(error).__name__)
    return out
