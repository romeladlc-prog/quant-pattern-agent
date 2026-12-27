"""Build one viewer snapshot from the existing engine. No new model here.

Values come from ``run_pattern_engine``; this module only renames, aligns and
stamps them. The expanding distribution of returns is the single statistic
computed here, with pandas, because the engine has no equivalent per-bar output.
"""
from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd

from src.features.statistical_features import calculate_statistical_features
from src.models.model_status import model_status
from src.patterns import QuantContextConfig, run_pattern_engine
from src.patterns.base import clean
from src.patterns.config import COMPONENTS
from src.patterns.evidence import bar_close_times, complete_bars
from src.structure.swings import confirmed_swings
from src.structure.trend_structure import classify_swings

from . import fixtures
from .contract import SCHEMA_VERSION, TIMEFRAMES, validate_snapshot

NY = "America/New_York"
MIN_BARS = 60
# Longest normal wait for a new bar: a holiday weekend, and for weekly bars one more week.
STALE_AFTER = {"1Day": pd.Timedelta(days=4), "1Week": pd.Timedelta(days=11)}
QUANT = {"1Day": QuantContextConfig()}
INTRADAY_QUANT = QuantContextConfig(min_train=150, refit_every=42)

# name: (evidence column, label, unit, status, pane, producer)
SERIES = {
    "mean_20": ("rolling_mean_20", "Media 20", "price", "descriptive", "price", "features"),
    "kalman_level": ("kalman_level", "Nivel Kalman", "price", "descriptive", "price", "kalman_local_level"),
    "support": ("nearest_support", "Soporte as-of", "price", "descriptive", "price", "levels"),
    "resistance": ("nearest_resistance", "Resistencia as-of", "price", "descriptive", "price", "levels"),
    "hmm_p_high": ("hmm_p_high", "HMM2 P(alta vol.)", "probability_of_state", "descriptive", "regime", "hmm2"),
    "markov_p_high": ("markov_p_high", "Markov2 P(alta vol.)", "probability_of_state", "descriptive", "regime", "markov2"),
    "garch_vol": ("garch_vol", "Volatilidad GARCH", "log_return_per_bar", "descriptive", "volatility", "garch"),
    "realized_vol_20": ("realized_volatility_20", "Vol. realizada 20 (suma)", "log_return_20_bars", "descriptive", "lab", "features"),
    "atr_14": ("atr", "ATR 14", "price", "descriptive", "lab", "features"),
    "log_return": ("log_return", "Retorno logarítmico", "log_return_per_bar", "observed", "lab", "features"),
    "zscore_20": ("zscore_20", "Z-score 20", "std", "descriptive", "lab", "features"),
    "momentum_20": ("momentum_20", "Momentum 20", "ratio", "descriptive", "lab", "features"),
    "hurst": ("hurst", "Hurst", "index", "descriptive", "lab", "hurst"),
    "permutation_entropy": ("permutation_entropy", "Entropía de permutación", "index", "descriptive", "lab", "permutation_entropy"),
    "relative_return_20": ("relative_return_20", "Retorno relativo 20", "ratio", "descriptive", "lab", "relative_strength"),
    "structural_state": ("structural_state", "Estructura", "category", "descriptive", "state", "structure"),
    "structure_4h": ("h4_structural_state", "Estructura 4H", "category", "descriptive", "state", "structure"),
    "structure_1d": ("d1_structural_state", "Estructura 1D", "category", "descriptive", "state", "structure"),
    "structure_1w": ("w1_structural_state", "Estructura 1W", "category", "descriptive", "state", "structure"),
}
FEATURES = {"skew_20": ("rolling_skew_20", "Asimetría 20"), "kurtosis_20": ("rolling_kurtosis_20", "Curtosis exc. 20"),
            "autocorr_lag1": ("autocorr_lag1", "Autocorrelación rezago 1"),
            "autocorr_lag5": ("autocorr_lag5", "Autocorrelación rezago 5"),
            "drawdown": ("drawdown", "Caída desde máximo")}

# Actions that leave the price in the same units.
SAME_UNITS = {"cash_dividend", "capital_gains_distribution", "name_change"}
# Smaller splits than 3:2 cannot be told from a normal move by looking at the price.
SPLIT_CHECK = float(np.log(1.5))-1e-9
# A jump between two bars near 2:1 or larger is reported when no action explains it.
UNEXPLAINED_JUMP = float(np.log(1.8))


class SnapshotError(Exception):
    """A request the service cannot answer; ``code`` is part of the API."""

    def __init__(self, code: str, message: str, status: int):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status

    def __reduce__(self):  # the worker pool pickles it
        return type(self), (self.code, self.message, self.status)


def _epoch(stamps) -> list[int]:
    return [int(pd.Timestamp(s).timestamp()) for s in stamps]


def _values(column: pd.Series) -> list:
    out = []
    for value in column.tolist():
        value = clean(value)
        if isinstance(value, float):
            value = float(f"{value:.10g}") if np.isfinite(value) else None
        out.append(value)
    return out


def _series(label, unit, status, pane, producer, values) -> dict:
    if all(v is None for v in values):
        status = "not_evaluable"
    return {"label": label, "unit": unit, "status": status, "pane": pane, "producer": producer,
            "values": values}


def _expanding(returns: pd.Series) -> dict:
    """Distribution of all returns known at each bar; never uses later bars."""
    window = returns.expanding(min_periods=MIN_BARS)
    stats = {"mean": window.mean(), "std": window.std(ddof=1), "skew": window.skew(), "kurtosis": window.kurt()}
    stats |= {f"q{int(q*100):02d}": window.quantile(q) for q in (.05, .25, .5, .75, .95)}
    return {f"dist_{k}": _series(f"Distribución {k}", "log_return_per_bar" if k not in ("skew", "kurtosis") else "index",
                                 "descriptive", "distribution", "expanding", _values(v)) for k, v in stats.items()}


def _patterns(results, known: list[int]) -> list[dict]:
    """One entry per episode with its history of changes. The history, not the
    final state, is what the client may show at an earlier decision_at."""
    episodes: dict[tuple, dict] = {}
    for r in results:
        if r.episode_id is None:
            continue
        step = {"state": r.state, "closed": r.invalidated_at is not None or r.expired_at is not None,
                "score": r.score, "components": {c: getattr(r, f"score_{c}") for c in COMPONENTS},
                "evidence_for": r.evidence_for, "evidence_against": r.evidence_against,
                "required_missing": r.required_conditions_missing,
                "not_evaluable": next((n.split(":", 1)[1].split(",") for n in r.notes
                                       if n.startswith("not_evaluable:")), []),
                "subtype": r.subtype}
        entry = episodes.setdefault((r.pattern_name, r.episode_id), {
            "id": f"{r.pattern_name}#{r.episode_id}", "name": r.pattern_name, "family": r.pattern_family,
            "direction": r.direction, "score_kind": r.score_kind, "status": "descriptive",
            "detected_bar": r.bar_index, "detected_at": known[r.bar_index], "timeline": []})
        last = entry["timeline"][-1] if entry["timeline"] else None
        if last is None or any(last[k] != v for k, v in step.items()):
            entry["timeline"].append({"bar": r.bar_index, "known_at": known[r.bar_index], **step})
    return sorted(episodes.values(), key=lambda e: (e["detected_bar"], e["name"]))


def _state(is_synthetic: bool, timeframe: str, as_of: pd.Timestamp, last: pd.Timestamp) -> str:
    if is_synthetic:
        return "synthetic"
    return "stale" if as_of-last > STALE_AFTER.get(timeframe, STALE_AFTER["1Day"]) else "current"


def _digest(payload) -> str:
    text = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode()).hexdigest()


def build_snapshot(ticker: str, timeframe: str, source: pd.DataFrame, *, as_of: pd.Timestamp,
                   benchmark: pd.DataFrame | None,
                   context_bars: dict[str, pd.DataFrame], context: dict,
                   price_adjustments: list[dict] = (), unexplained_jumps: list[int] = ()) -> dict:
    """``source`` and the other frames must already be limited to ``as_of``.

    ``source`` needs an ``available_at`` column: it is read, never derived here.
    """
    bars = complete_bars(source)
    if len(bars) < MIN_BARS:
        raise SnapshotError("insufficient_history", f"{len(bars)} barras completas; se requieren {MIN_BARS}.", 422)
    run = run_pattern_engine(ticker, timeframe, bars, benchmark=benchmark, context_bars=context_bars,
                             quant_config=QUANT.get(timeframe, INTRADAY_QUANT))
    frame = run.evidence
    closes = bar_close_times(bars, timeframe)
    known = _epoch(bars.available_at)
    columns = {name: _values(bars[name].astype(float)) for name in ("open", "high", "low", "close", "volume")}
    series = {}
    for name, (column, *meta) in SERIES.items():
        values = _values(frame[column]) if column in frame else [None]*len(bars)
        series[name] = _series(*meta, values)
    features = calculate_statistical_features(bars)
    for name, (column, label) in FEATURES.items():
        series[name] = _series(label, "index" if name != "drawdown" else "ratio", "descriptive", "lab",
                               "features", _values(features[column]))
    series |= _expanding(frame.log_return)
    opened = _epoch(bars.timestamp)
    swings = classify_swings(confirmed_swings(bars))
    models = {s["producer"] for s in series.values()} & {"kalman_local_level", "hmm2", "markov2", "garch",
                                                         "hurst", "permutation_entropy"}
    payload = {
        "schema_version": SCHEMA_VERSION,
        "context": {"ticker": ticker, "timeframe": timeframe, "as_of": int(as_of.timestamp()), **context},
        "data_status": {"state": _state(context["is_synthetic"], timeframe, as_of, bars.available_at.iloc[-1]),
                        "last_available_at": known[-1], "complete_bars": len(bars),
                        "partial_bars_excluded": len(source)-len(bars),
                        "unexplained_jumps": list(unexplained_jumps)},
        "bars": {"open_time": opened, "close_time": _epoch(closes), "available_at": known, **columns},
        "price_adjustments": list(price_adjustments),
        "series": series,
        "swings": [{"open_time": opened[s.bar_index], "known_at": known[s.confirmation_index],
                    "kind": s.type, "price": float(s.price_level), "label": clean(s.structure_label)}
                   for s in swings.itertuples()],
        "patterns": _patterns(run.results, known),
        "models": {name: model_status(name).as_dict() for name in sorted(models)},
        "warnings": list(run.meta.get("quant_attrs", {}).get("warnings", [])),
    }
    payload["content_hash"] = _digest(payload["bars"])
    payload["snapshot_id"] = _digest(payload)
    return validate_snapshot(payload)


def synthetic_snapshot(ticker: str, timeframe: str, as_of: pd.Timestamp | None = None) -> dict:
    """Recompute everything from inputs published by ``as_of``."""
    if ticker not in fixtures.TICKERS or timeframe not in TIMEFRAMES:
        raise SnapshotError("unknown_context", f"No hay fixture para {ticker} {timeframe}.", 404)
    end = fixtures.last_available_at()
    stamp = end if as_of is None else as_of
    if stamp > end:
        raise SnapshotError("as_of_out_of_range", f"El último dato sintético es de {end.isoformat()}.", 422)
    inputs = fixtures.load(ticker, stamp)
    if timeframe not in inputs.bars:
        raise SnapshotError("insufficient_history", "No hay barras publicadas en esa fecha.", 422)
    others = {tf: frame for tf, frame in inputs.bars.items() if tf != timeframe}
    return build_snapshot(
        ticker, timeframe, inputs.bars[timeframe], as_of=stamp,
        benchmark=inputs.benchmark.get(timeframe), context_bars=others,
        context={"session": "regular", "feed": "synthetic", "adjustment": "none", "source": "fixture",
                 "currency": "USD", "is_synthetic": True, "calendar": "weekdays_no_holidays",
                 "availability_basis": "reconstructed", "data_version": fixtures.VERSION, "adjustment_as_of": None,
                 "benchmark": fixtures.BENCHMARK[0]})


def _rescaled_by(adjustment: str) -> set[str]:
    """Action types whose effect ``adjustment`` already removed from past prices."""
    splits = {"forward_split", "reverse_split"} if adjustment in ("split", "all", "split_asof", "split_dividend_asof") else set()
    return splits | ({"cash_dividend"} if adjustment in ("dividend", "all", "split_dividend_asof") else set())


def _dates(stamps: pd.Series) -> pd.Series:
    return stamps.dt.tz_convert(NY).dt.date


def _price_gap(bars: pd.DataFrame, day) -> float | None:
    """Log fall of the price across ``day``, or None if the bars do not span it."""
    closed = _dates(bars.close_time)
    if bars.empty or not _dates(bars.open_time).iloc[0] < day <= closed.iloc[-1]:
        return None
    after = int((closed < day).sum())
    row = bars.iloc[after]
    # A weekly bar can hold the action inside it; then only its close is on the new scale.
    price = row.open if row.open_time.tz_convert(NY).date() >= day else row.close
    return float(np.log((bars.close.iloc[after-1] if after else row.open)/price))


def _split_actions(dataset, bars: pd.DataFrame, actions: pd.DataFrame, as_of: pd.Timestamp,
                   adjusted: pd.Timestamp | None) -> pd.DataFrame:
    """Actions already folded into ``bars``. Raises if the units of the prices change inside them."""
    meta, rescaled = dataset.meta, _rescaled_by(dataset.meta.adjustment)
    if bars.empty:
        return actions.iloc[:0]
    mine = actions.loc[actions.symbol.eq(meta.symbol) & (actions.known_at <= as_of)
                       & actions.ex_date.map(lambda day: day > _dates(bars.open_time).iloc[0]).astype(bool)]
    folded = mine.type.isin(rescaled)
    if adjusted is not None:
        # The adjustment only holds what was known, and in effect, when it was made.
        folded &= (mine.known_at <= adjusted) & mine.ex_date.map(lambda day: day <= adjusted.tz_convert(NY).date()).astype(bool)
    broken = []
    for action, done in zip(mine.itertuples(), folded):
        gap = _price_gap(bars, action.ex_date)
        if gap is None or action.type in SAME_UNITS:
            continue
        expected = 0. if pd.isna(action.split_ratio) else float(np.log(action.split_ratio))
        # An adjusted series that still falls by most of the ratio was adjusted without this action.
        if not done or (abs(expected) >= SPLIT_CHECK and gap/expected > .5):
            broken.append(f"{action.type} {action.ex_date}")
    if broken:
        raise SnapshotError("unadjusted_action", f"{meta.symbol} tiene precios sin ajustar por: {', '.join(broken)}.", 422)
    return mine.loc[folded].sort_values("known_at")


def _unexplained_jumps(bars: pd.DataFrame, actions: pd.DataFrame, symbol: str) -> list[int]:
    """When each jump of split size with no action on record became known: the table may be incomplete."""
    jump = np.log(bars.open.astype(float)/bars.close.astype(float).shift(1)).abs() >= UNEXPLAINED_JUMP
    listed = list(actions.loc[actions.symbol.eq(symbol), "ex_date"])
    opened, previous = _dates(bars.open_time), _dates(bars.close_time).shift(1)
    return [int(bars.available_at[i].timestamp()) for i in bars.index[jump]
            if not any(previous[i] < day <= opened[i] for day in listed)]


def dataset_snapshot(datasets: dict[str, object], timeframe: str, *, as_of: pd.Timestamp,
                     actions: pd.DataFrame, benchmark: object | None = None) -> dict:
    """Snapshot of market data that follows the bar contract of #11.

    ``datasets`` maps each timeframe to a ``BarDataset`` (``bars`` and ``meta``).
    Bars not available at ``as_of`` never reach the engine. ``actions`` is the table
    of ``src.data.corporate_actions`` for the asset and the benchmark; it is required,
    and may be empty, because without it an unadjusted split looks like a crash.
    """
    chosen = datasets[timeframe]
    meta = chosen.meta
    series = ("symbol", "session", "feed", "adjustment", "adjustment_asof", "source", "currency")
    for tf, other in datasets.items():
        if other.meta.timeframe != tf or any(getattr(other.meta, k) != getattr(meta, k) for k in series):
            raise SnapshotError("mixed_sources", f"La serie {tf} no comparte origen o ajuste con {timeframe}.", 422)
    if benchmark is not None and any(getattr(benchmark.meta, k) != getattr(meta, k)
                                     for k in ("timeframe", *series[1:])):
        raise SnapshotError("mixed_sources", "La referencia no comparte origen o ajuste con el activo.", 422)

    def known(dataset) -> pd.DataFrame:
        bars = dataset.bars
        return bars.loc[bars.is_complete & (bars.available_at <= as_of)].reset_index(drop=True)

    adjusted = None
    for dataset in [*datasets.values(), *([] if benchmark is None else [benchmark])]:
        if as_of > dataset.meta.ingested_at:
            raise SnapshotError("as_of_out_of_range", f"Los datos se descargaron el {dataset.meta.ingested_at.isoformat()}.", 422)
        if _rescaled_by(meta.adjustment):
            # A provider adjusts with everything it knows when it answers.
            adjusted = dataset.meta.adjustment_asof or dataset.meta.ingested_at
            if adjusted > as_of:
                raise SnapshotError("adjusted_after_as_of", f"Los precios de {dataset.meta.symbol} incluyen ajustes conocidos hasta "
                                    f"{adjusted.isoformat()}, después de la fecha pedida.", 422)
        folded = _split_actions(dataset, known(dataset), actions, as_of, adjusted)
        if dataset is chosen:
            applied = folded

    bars = chosen.bars
    # Incomplete bars stay in the source only so that the snapshot can count them as excluded.
    source = bars.loc[(bars.available_at <= as_of) | (~bars.is_complete & (bars.open_time <= as_of))]
    basis = "reconstructed" if (known(chosen).availability_basis == "reconstructed").any() else "observed"
    return build_snapshot(
        meta.symbol, timeframe, source, as_of=as_of,
        benchmark=None if benchmark is None else known(benchmark),
        context_bars={tf: known(other) for tf, other in datasets.items() if tf != timeframe},
        context={"session": meta.session, "feed": meta.feed, "adjustment": meta.adjustment, "source": meta.source,
                 "currency": meta.currency, "is_synthetic": False, "calendar": meta.calendar,
                 "availability_basis": basis, "data_version": meta.data_version,
                 "adjustment_as_of": None if adjusted is None else int(adjusted.timestamp()),
                 "benchmark": None if benchmark is None else benchmark.meta.symbol},
        price_adjustments=[{"type": a.type, "known_at": int(a.known_at.timestamp()),
                            "split_ratio": None if pd.isna(a.split_ratio) else float(a.split_ratio)}
                           for a in applied.itertuples()],
        unexplained_jumps=_unexplained_jumps(known(chosen), actions, meta.symbol))
