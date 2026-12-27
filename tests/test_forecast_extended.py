"""Protocol AC-06/2: fixed rules, absurd forecasts, periods and sealed data (#14), offline."""
import json

import numpy as np
import pandas as pd
import pytest

import validate_forecasts_extended as study
from src.validation.forecast_evaluation import ForecastConfig, forecast_records
from src.validation.forecast_models import replace_absurd, variance_forecasts
from test_forecast_evaluation import close_from, garch_returns


def test_absurd_forecasts_are_replaced_for_any_model_and_records_are_not():
    squares = garch_returns(400).pow(2)
    top = squares.max()
    entry = lambda v: {"values": {1: v, 5: 5*squares.mean()}, "status": "ok", "note": ""}
    out = replace_absurd({"huge": entry(11*top), "nan": entry(np.nan), "negative": entry(-1.0),
                          "tiny": entry(squares.mean()/200), "record": entry(5*top)}, squares)
    for name in ("huge", "nan", "negative", "tiny"):
        assert out[name]["values"][1] == pytest.approx(squares.mean())
        assert out[name]["replaced"] == [1] and "replaced" in out[name]["note"]
        assert out[name]["values"][5] == entry(0)["values"][5]  # other horizons stay
    assert out["record"]["values"][1] == 5*top and not out["record"]["replaced"]


def test_robust_mode_keeps_egarch_to_one_step_and_counts_failures(monkeypatch):
    r = garch_returns(400)
    out = variance_forecasts(r, (1, 5), robust=True)
    assert set(out["EGARCH"]["values"]) == {1} and set(out["GARCH"]["values"]) == {1, 5}
    monkeypatch.setattr("src.validation.forecast_models.fit_arch_families", lambda _: {})
    cfg = ForecastConfig(horizons=(1, 5), min_train=380, step=10, robust=True)
    rows = forecast_records("S", close_from(r), cfg, returns_too=False)
    garch = rows.loc[rows.model.eq("GARCH") & rows.target.eq("variance")]
    assert garch.status.eq("fallback").all() and garch.forecast.notna().all()
    egarch = rows.loc[rows.model.eq("EGARCH") & rows.target.eq("variance")]
    assert len(egarch) and egarch.horizon.eq(1).all()  # a failed fit adds no other horizon


def test_a_failed_return_fit_predicts_zero_and_keeps_the_date(monkeypatch):
    def broken(*args, **kwargs):
        raise ValueError("no fit")
    monkeypatch.setattr("src.validation.forecast_models.fit_autoreg", broken)
    close = close_from(garch_returns(400))
    for robust, status in ((True, "fallback"), (False, "fit_failed")):
        cfg = ForecastConfig(horizons=(1, 5), min_train=380, step=10, robust=robust)
        rows = forecast_records("S", close, cfg)
        failed = rows.loc[rows.model.eq("AutoReg")]
        assert failed.status.eq(status).all()
        assert failed.forecast.eq(0).all() if robust else failed.forecast.isna().all()


def test_robust_forecasts_ignore_the_future():
    close = close_from(garch_returns(420))
    cfg = ForecastConfig(horizons=(1, 5), min_train=380, step=10, robust=True)
    changed = close.copy()
    changed.iloc[400:] *= 1.3
    a, b = (forecast_records("S", c, cfg) for c in (close, changed))
    past = a.origin < close.index[400]
    assert past.any()
    pd.testing.assert_series_equal(a.forecast[past], b.forecast[past], check_exact=True)


def fake_losses(gain, recent_gain):
    rng = np.random.default_rng(0)
    rows = []
    for d in pd.bdate_range("2018-01-01", "2026-06-30", freq="5B", tz="UTC"):
        late = d >= pd.Timestamp(study.RECENT, tz="UTC")
        for a in ("A", "B", "C"):
            base = {"asset": a, "origin": d, "label_end": d + pd.Timedelta(days=7), "status": "ok"}
            for m in ("EWMA", "persistence", "HAR", "GARCH", "GJR-GARCH", "EGARCH"):
                shift = (recent_gain if late else gain) if m == "GARCH" else 0
                rows.append({**base, "target": "variance", "horizon": 5, "model": m,
                             "qlike": rng.normal(0, .1) - shift, "se": np.nan})
    return pd.DataFrame(rows)


def test_candidates_need_every_condition():
    pick = lambda f: study.decide(study.compare(f, study.CONFIG), f).set_index(
        ["family", "model"]).candidate[("variance_vs_ewma", "GARCH")]
    good = fake_losses(.2, .2)
    assert pick(good)
    assert not pick(fake_losses(.2, -.2))  # did not hold in the recent period
    assert not pick(fake_losses(0, .2))
    failing = good.copy()
    failing.loc[failing.model.eq("GARCH") & failing.origin.dt.year.eq(2019), "status"] = "fallback"
    assert not pick(failing)
    decisions = study.decide(study.compare(good, study.CONFIG), good)
    assert decisions.candidate.sum() == 1


def test_a_skewed_difference_is_an_indication_and_never_a_candidate():
    frame = fake_losses(.2, .2)
    dates = frame.loc[frame.label_end < pd.Timestamp("2023-01-01", tz="UTC")].origin.unique()
    spike = frame.model.eq("GARCH") & frame.origin.isin(dates[::60])
    frame.loc[spike, "qlike"] -= 5  # a few dates carry the gain
    tests = study.compare(frame, study.CONFIG)
    row = tests.loc[tests.scope.eq("ALL") & tests.model.eq("GARCH") & tests.period.eq("unseen")].iloc[0]
    assert abs(row.skewness) > study.MAX_SKEWNESS and row.reading not in ("lower_loss", "higher_loss")
    assert not study.decide(tests, frame).candidate.any()


def test_stress_months_are_left_out_of_the_sensitivity_only():
    frame = fake_losses(0, 0)
    tests = study.compare(frame, study.CONFIG)
    pooled = tests.loc[tests.scope.eq("ALL") & tests.model.eq("GARCH")].set_index("period").dates
    inside = frame.loc[frame.label_end.ge("2020-02-01") & frame.origin.lt("2020-07-01")].origin.nunique()
    assert inside > 15 and pooled["unseen"] - pooled["unseen_without_stress"] == inside


def test_a_label_crossing_the_period_boundary_is_in_neither():
    frame = fake_losses(0, 0)
    tests = study.compare(frame, study.CONFIG)
    pooled = tests.loc[tests.scope.eq("ALL") & tests.model.eq("GARCH")].set_index("period").dates
    recent = pd.Timestamp(study.RECENT, tz="UTC")
    crossing = frame.loc[(frame.origin < recent) & (frame.label_end >= recent)].origin.nunique()
    assert crossing > 0 and pooled["unseen"] + pooled["recent"] == frame.origin.nunique() - crossing


def test_selection_uses_dates_only_and_sealed_bars_stop_the_run(tmp_path):
    stamps = pd.bdate_range("2016-01-04", periods=600, tz="UTC")
    bars = pd.DataFrame({"timestamp": stamps, "close": 100.0})
    kept, excluded = study.select({"SPY": bars, "NEW": bars.iloc[50:], "GAP": bars.drop(index=[7])})
    assert set(kept) == {"SPY", "GAP"} and set(excluded) == {"NEW"}
    # Each gap is under 1%, but together they leave too few common dates.
    gaps = {f"G{k}": bars.drop(index=range(10*k, 10*k + 3 + (k == 1))) for k in range(1, 4)}
    kept, excluded = study.select({"SPY": bars, **gaps})
    assert list(kept) == ["SPY", "G2", "G3"] and list(excluded) == ["G1"]
    late = bars.assign(timestamp=pd.bdate_range(end="2026-09-21", periods=600, tz="UTC"))
    with pytest.raises(ValueError, match="sealed"):
        study.run({"SPY": late}, {}, study.CONFIG, tmp_path/"x", {}, min_assets=1)
    with pytest.raises(ValueError, match="usable assets"):
        study.run({"SPY": bars}, {}, study.CONFIG, tmp_path/"x", {})
    assert not (tmp_path/"x").exists()


def test_the_export_must_cover_the_fixed_universe(tmp_path, capsys):
    (tmp_path/"metadata.json").write_text(json.dumps({"SPY": {}}))
    with pytest.raises(SystemExit):
        study.main(["--csv-dir", str(tmp_path), "--out", str(tmp_path/"out")])
    assert "exactly the protocol universe" in capsys.readouterr().out
