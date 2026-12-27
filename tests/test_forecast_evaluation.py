"""Offline tests for future targets, causal forecasts and paired comparisons (#14)."""
import numpy as np
import pandas as pd
import pytest

from src.models.volatility_models import ARCH_SPECS, arch_one_step, fit_arch_families
from src.validation.forecast_evaluation import (ForecastConfig, add_losses, forecast_records, holm,
                                                mean_test, paired_comparison, score_table)
from src.validation.forecast_models import (VARIANCE_MODELS, arch_forecasts, ewma_variance,
                                            har_forecast, return_forecasts, variance_forecasts)
from src.validation.forecast_targets import (daily_log_returns, future_return, future_variance,
                                             rv20_next)


def garch_returns(n=420, seed=5, mu=0.0):
    rng = np.random.default_rng(seed)
    values, variance = np.empty(n), 1.0
    for t in range(n):
        values[t] = np.sqrt(variance)*rng.standard_normal()
        variance = 0.05 + 0.10*values[t]**2 + 0.85*variance
    index = pd.bdate_range("2024-01-02", periods=n, tz="UTC")
    return pd.Series(values/100 + mu, index=index, name="log_return")


def close_from(returns):
    first = returns.index[0] - pd.Timedelta(days=1)
    return pd.concat([pd.Series([100.0], index=[first]), 100*np.exp(returns.cumsum())])


def test_targets_use_only_returns_after_the_decision():
    r = pd.Series([.01, -.02, .03, .04, -.05], index=pd.bdate_range("2024-01-01", periods=5, tz="UTC"))
    v, m = future_variance(r, 2), future_return(r, 2)
    assert v.iloc[0] == pytest.approx(.02**2 + .03**2)
    assert m.iloc[0] == pytest.approx(.01)
    assert v.iloc[-2:].isna().all() and m.iloc[-2:].isna().all()  # immature labels
    with pytest.raises(ValueError):
        future_variance(r, 0)


def test_rv20_next_is_mostly_known_at_the_decision():
    r = garch_returns(60)
    out = rv20_next(r)
    t = 40
    assert out.known_variance.iloc[t] == pytest.approx((r.iloc[t-18:t+1]**2).sum())
    assert out.target_variance.iloc[t] == pytest.approx((r.iloc[t-18:t+2]**2).sum())


def test_unadjusted_split_and_bad_prices_fail_closed():
    close = close_from(garch_returns(200))
    split = close.copy()
    split.iloc[120:] /= 10
    with pytest.raises(ValueError, match="split"):
        daily_log_returns(split)
    with pytest.raises(ValueError, match="positive"):
        daily_log_returns(close.where(close.index != close.index[5]))
    assert len(daily_log_returns(close)) == 200


@pytest.fixture(scope="module")
def small_run():
    cfg = ForecastConfig(horizons=(1, 5, 20), min_train=252, step=20)
    close = close_from(garch_returns(330))
    return cfg, close, forecast_records("S", close, cfg)


def test_perturbing_the_future_never_changes_past_forecasts(small_run):
    cfg, close, base = small_run
    cut = 290
    changed = close.copy()
    changed.iloc[cut:] *= np.exp(np.random.default_rng(0).normal(0, .1, len(close)-cut))
    other = forecast_records("S", changed, cfg)
    boundary = close.index[cut-1]
    keep = ["origin", "target", "horizon", "model", "forecast", "status"]
    # rv20_next is stored as known part + forecast: both are fixed at the origin.
    a = base.loc[base.origin.le(boundary), keep].reset_index(drop=True)
    b = other.loc[other.origin.le(boundary), keep].reset_index(drop=True)
    assert len(a) > 50
    pd.testing.assert_frame_equal(a, b, check_exact=True)
    assert not base.forecast.equals(other.forecast)


def test_labels_end_h_bars_after_the_origin_and_evaluation_end_is_respected(small_run):
    cfg, close, base = small_run
    position = pd.Series(range(len(close)), index=close.index)
    gap = position.loc[base.label_end].to_numpy() - position.loc[base.origin].to_numpy()
    assert (gap == base.horizon).all()
    end = base.loc[base.horizon.eq(1), "label_end"].unique()[2]  # a date where a label ends
    sealed = forecast_records("S", close, ForecastConfig(
        horizons=(1, 20), step=20, evaluation_end=str(end.date())), returns_too=False)
    assert sealed.label_end.max() == end
    # Daily bars are stamped at 04:00 or 05:00 UTC: the named date is still included.
    shifted = close.set_axis(close.index + pd.Timedelta(hours=5))
    sealed = forecast_records("S", shifted, ForecastConfig(
        horizons=(1, 20), step=20, evaluation_end=str(end.date())), returns_too=False)
    assert sealed.label_end.max() == end + pd.Timedelta(hours=5)


def test_variance_units_and_drift_term():
    r = garch_returns(400, mu=0.01)
    out = variance_forecasts(r, (1, 5, 20))
    assert set(out) == set(VARIANCE_MODELS)
    for name, entry in out.items():
        # 1% daily volatility plus 1% drift: E[r^2] about 2e-4 per bar.
        assert 0.3e-4 < entry["values"][1] < 10e-4, name
        assert entry["values"][20] > entry["values"][5] > entry["values"][1], name


def test_ewma_and_har_match_their_definitions():
    r = pd.Series([.01, .02, .03])
    weights = np.array([.94**2, .94, 1])
    assert ewma_variance(r) == pytest.approx((weights @ np.array([1, 4, 9])*1e-4)/weights.sum())
    constant = pd.Series(np.full(200, 2e-4))
    assert har_forecast(constant, 5)[0] == pytest.approx(5*2e-4)
    spike = pd.Series(np.random.default_rng(1).uniform(1e-4, 2e-4, 200))
    spike.iloc[-1] = 1.0  # extrapolation is replaced by the training mean and flagged
    value, flagged = har_forecast(spike, 1)
    assert flagged and value < 0.01


def test_failed_arch_fit_is_visible_and_not_replaced(monkeypatch):
    monkeypatch.setattr("src.validation.forecast_models.fit_arch_families", lambda r: {})
    out = arch_forecasts(garch_returns(200), (1, 5))
    assert all(e["status"] == "fit_failed" and np.isnan(e["values"][1]) for e in out.values())


def test_return_forecasts_reject_misaligned_prices():
    r = garch_returns(200)
    close = close_from(r)
    out = return_forecasts(r, close, (1, 5))
    assert out["zero"]["values"] == {1: 0.0, 5: 0.0}
    assert out["hist_mean"]["values"][5] == pytest.approx(5*r.mean())
    with pytest.raises(ValueError):
        return_forecasts(r.iloc[:-1], close, (1,))


def test_scores_use_only_cells_shared_by_all_models(small_run):
    _, _, base = small_run
    broken = base.copy()
    mask = broken.model.eq("EGARCH") & broken.origin.eq(broken.origin.min())
    broken.loc[mask, "forecast"] = np.nan
    table = score_table(add_losses(broken))
    part = table.loc[table.target.eq("variance") & table.horizon.eq(1)]
    assert part.common_cells.nunique() == 1
    assert part.common_cells.iloc[0] == part.cells.iloc[0] - 1
    assert part.set_index("model").loc["EGARCH", "forecasts"] == part.cells.iloc[0] - 1


def loss_frame(n, assets=("A", "B"), shift=0.0, seed=0):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2024-01-01", periods=n, tz="UTC")
    rows = []
    for d in dates:
        shock = rng.normal()
        for a in assets:
            rows += [{"target": "variance", "horizon": 1, "origin": d, "asset": a, "model": m,
                      "qlike": rng.normal(0, .3) + (shift + shock*.3 if m == "M" else 0)}
                     for m in ("M", "ref")]
    return pd.DataFrame(rows)


def test_comparison_is_paired_by_date_not_by_cell():
    cfg = ForecastConfig()
    frame = loss_frame(80)
    out = paired_comparison(frame, cfg, "variance", "ref", "qlike")
    pooled = out.loc[out.scope.eq("ALL")].iloc[0]
    assert pooled.dates == 80 and pooled.cells == 160
    # A date missing one asset is dropped from the pooled series only.
    gap = frame.drop(frame.index[(frame.asset == "B") & (frame.origin == frame.origin.min())])
    out = paired_comparison(gap, cfg, "variance", "ref", "qlike").set_index("scope")
    assert out.loc["ALL", "dates"] == 79 and out.loc["A", "dates"] == 80


def test_reading_needs_sample_and_a_clear_difference():
    cfg = ForecastConfig()
    read = lambda f: paired_comparison(f, cfg, "variance", "ref", "qlike").set_index("scope").loc[
        "ALL", "reading"]
    assert read(loss_frame(20, shift=-3)) == "insufficient_sample"
    assert read(loss_frame(120, shift=-3)) == "lower_loss"
    assert read(loss_frame(120, shift=3)) == "higher_loss"


def test_overlap_reduces_independent_dates():
    cfg = ForecastConfig(step=5)
    frame = loss_frame(80).assign(horizon=20)
    row = paired_comparison(frame, cfg, "variance", "ref", "qlike").set_index("scope").loc["ALL"]
    assert row.independent_dates == 20 and row.reading == "insufficient_sample"


def test_inference_helpers():
    p = pd.Series([.01, .04, np.nan, .03])
    assert holm(p).round(6).tolist()[:2] == [.03, .06] and np.isnan(holm(p).iloc[2])
    d = np.random.default_rng(0).normal(1, 1, 100)
    out = mean_test(d)
    assert 0.05 < out["se"] < 0.2 and out["p_value"] < 1e-3
    assert out["ci_low"] < d.mean() < out["ci_high"]
    assert np.isnan(mean_test(np.zeros(20))["p_value"])  # identical forecasts: no test


def test_false_positive_rate_with_overlapping_labels():
    """Equal models, 120 dates, labels overlapping 4 dates: close to nominal 5%."""
    rng = np.random.default_rng(1)
    hits = [mean_test(np.convolve(rng.standard_t(5, 123), np.ones(4), "valid"))["p_value"] < .05
            for _ in range(2000)]
    assert 0.03 < np.mean(hits) < 0.08


@pytest.mark.parametrize("shock", [0.05, -2.3])
def test_arch_one_step_ignores_later_returns(shock):
    """Phase 4 filter: a later shock, even a raw 10:1 split, changes no past value."""
    returns = garch_returns(420)
    fits = fit_arch_families(returns.iloc[:260])
    assert set(fits) == set(ARCH_SPECS)
    changed = returns.copy()
    changed.iloc[380] += shock
    for name, fit in fits.items():
        full = arch_one_step(fit, changed, 260).iloc[260:350]
        cut = arch_one_step(fit, returns.iloc[:350], 260).iloc[260:]
        pd.testing.assert_series_equal(full, cut, check_exact=True, obj=name)


def test_validator_writes_the_protocol_and_stops_on_a_split(tmp_path):
    from validate_forecasts import run
    from validate_regime_reproducibility import synthetic_bars
    cfg = ForecastConfig(horizons=(1, 5), min_train=252, step=20)
    data = synthetic_bars(310, ["X", "Y"])
    scores, tests = run(data, cfg, tmp_path/"ok", "test", {"source": "synthetic"})
    names = {p.name for p in (tmp_path/"ok").iterdir()}
    assert {"protocol.json", "forecasts.csv", "scores.csv", "comparisons.csv", "summary.md"} <= names
    assert set(scores.target) == {"variance", "return", "rv20_next"}
    assert tests.reading.eq("insufficient_sample").all()  # three dates prove nothing
    data["SYN_Y"].loc[200:, ["open", "high", "low", "close"]] /= 10
    with pytest.raises(ValueError, match="SYN_Y: suspected unadjusted split"):
        run(data, cfg, tmp_path/"bad", "test", {"source": "synthetic"})
    assert not (tmp_path/"bad").exists()
