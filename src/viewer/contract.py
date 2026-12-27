"""Viewer snapshot contract: version, vocabulary and invariants.

A snapshot is everything the viewer may show for one context (ticker,
timeframe, session, feed, adjustment) at one instant ``as_of``. Every element
carries the UTC epoch second at which it became known, so the client can move
``decision_at`` backwards and hide what was not known yet. The rule is
``known_at <= decision_at`` and it applies to every layer, not only to candles.

See docs/VIEWER_CONTRACT.md for the field reference.
"""
from __future__ import annotations

import math

SCHEMA_VERSION = "quant.viewer.snapshot/0.3.0"
TIMEFRAMES = ("1Hour", "4Hour", "1Day", "1Week")
AVAILABILITY = ("reconstructed", "observed")
FEEDS = ("synthetic", "iex", "sip")
DATA_STATES = ("synthetic", "current", "stale", "empty")
# How far each output may be trusted; the UI prints it next to the value.
STATUSES = ("observed", "descriptive", "experimental", "validated", "not_evaluable")
BAR_FIELDS = ("open_time", "close_time", "available_at", "open", "high", "low", "close", "volume")
CONTEXT_FIELDS = ("ticker", "timeframe", "session", "feed", "adjustment", "as_of", "source",
                  "currency", "is_synthetic", "calendar", "availability_basis", "data_version",
                  "adjustment_as_of", "benchmark")


class ContractError(ValueError):
    """A snapshot breaks an invariant and must not reach the viewer."""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ContractError(message)


def _finite_or_none(values) -> bool:
    return all(v is None or (not isinstance(v, float) or math.isfinite(v)) for v in values)


def validate_snapshot(snapshot: dict) -> dict:
    """Return ``snapshot`` unchanged, or raise ``ContractError``."""
    _require(snapshot.get("schema_version") == SCHEMA_VERSION, "schema_version")
    context = snapshot["context"]
    _require(set(CONTEXT_FIELDS) <= set(context), "context: missing fields")
    _require(context["timeframe"] in TIMEFRAMES, "context: timeframe")
    _require(context["feed"] in FEEDS, "context: feed")
    _require(context["availability_basis"] in AVAILABILITY, "context: availability_basis")
    _require(context["is_synthetic"] == (context["feed"] == "synthetic"),
             "synthetic data must use the synthetic feed, and only it")
    _require(snapshot["data_status"]["state"] in DATA_STATES, "data_status: state")
    _require((snapshot["data_status"]["state"] == "synthetic") <= context["is_synthetic"],
             "data_status: synthetic state on market data")
    as_of, bars = context["as_of"], snapshot["bars"]
    adjusted = context["adjustment_as_of"]
    _require(adjusted is None or adjusted <= as_of, "context: prices adjusted after as_of")
    _require(all(a["known_at"] <= as_of for a in snapshot["price_adjustments"]), "price_adjustments: known_at")
    _require(all(t <= as_of for t in snapshot["data_status"]["unexplained_jumps"]), "unexplained_jumps: known_at")
    n = len(bars["open_time"])
    for name in BAR_FIELDS:
        _require(len(bars[name]) == n, f"bars.{name}: length")
        _require(all(v is not None for v in bars[name]) and _finite_or_none(bars[name]),
                 f"bars.{name}: missing or non-finite value")
    opened, closed, known = bars["open_time"], bars["close_time"], bars["available_at"]
    _require(all(a < b for a, b in zip(opened, opened[1:])), "bars: open_time not increasing")
    _require(all(a <= b for a, b in zip(known, known[1:])), "bars: available_at decreases")
    _require(all(o < c <= k for o, c, k in zip(opened, closed, known)),
             "bars: need open_time < close_time <= available_at")
    _require(not known or known[-1] <= as_of, "bars: bar not available at as_of")
    _require(all(l <= min(o, c) and max(o, c) <= h for o, h, l, c in
                 zip(bars["open"], bars["high"], bars["low"], bars["close"])), "bars: OHLC order")
    for name, series in snapshot["series"].items():
        _require(len(series["values"]) == n, f"series.{name}: length")
        _require(_finite_or_none(series["values"]), f"series.{name}: non-finite value")
        _require(series["status"] in STATUSES, f"series.{name}: status")
    for swing in snapshot["swings"]:
        _require(swing["open_time"] < swing["known_at"] <= as_of, "swings: known_at")
    for pattern in snapshot["patterns"]:
        steps = pattern["timeline"]
        _require(bool(steps), "patterns: empty timeline")
        _require(pattern["detected_at"] == steps[0]["known_at"], "patterns: detected_at")
        _require(all(a["known_at"] < b["known_at"] for a, b in zip(steps, steps[1:])),
                 "patterns: timeline order")
        _require(steps[-1]["known_at"] <= as_of, "patterns: step after as_of")
        _require(pattern["score_kind"] == "convergence_score", "patterns: score_kind")
    return snapshot
