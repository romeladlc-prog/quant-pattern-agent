"""Real-data check of dividends and ticker changes against Alpaca (issue #12). Read-only.

Usage: python validate_corporate_actions.py
Needs the local .env. No bar after ``LAST_DAY`` is requested. Nothing is stored except
``data_access_results/corporate_actions.json``: dates, counts and differences in basis
points, never prices or dividend amounts, so it can be quoted in an issue.
"""
from __future__ import annotations

import json
import sys
import warnings
from datetime import date, timedelta

import numpy as np
import pandas as pd

from src.data import alpaca_client as client
from src.data import market_calendar as mc
from src.data.bar_contract import BarDataset
from src.data.corporate_actions import adjust_as_of, download_actions, symbol_on, total_return_index
from src.security import redact_secrets
from validate_alpaca_access import OUT

START, LAST_DAY = date(2021, 1, 4), date(2026, 9, 18)
# Quarterly payers, one special dividend (COST), splits plus dividends (NVDA, AVGO), ETFs.
PAYERS = ("KO", "JPM", "XOM", "MSFT", "COST", "NVDA", "AVGO", "SPY", "QQQ")
RENAMES = (("FB", "META"), ("ANTM", "ELV"), ("VIAC", "PARA"), ("SQ", "XYZ"))
REUSED = ("META", "METV", "FB", date(2021, 11, 15))  # ticker, its former owner now, META's old ticker, day
CENT = .01
# Published amounts for the two ex-dates where Alpaca's adjusted bars and its own list differ.
# https://stockanalysis.com/etf/spy/dividend/ and https://www.digrin.com/stocks/detail/QQQ/
PUBLISHED_TOLERANCE = .01  # one close rounded to the cent explains up to this much of a 0.52 dividend
PUBLISHED = {("SPY", date(2026, 3, 20)): 1.797, ("QQQ", date(2022, 9, 19)): .5186}


def utc_day(day: date) -> pd.Timestamp:
    return pd.Timestamp(day, tz=mc.NY).tz_convert("UTC")


def bars(symbol: str, start: date, end: date, adjustment="raw", asof=None) -> BarDataset:
    if end > LAST_DAY:
        raise ValueError(f"No se piden barras posteriores al {LAST_DAY}.")
    return client.download_dataset(symbol, utc_day(start), utc_day(end + timedelta(days=1)), "1Day",
                                   feed="sip", adjustment=adjustment, asof=asof)


def compare_adjustment(raw: BarDataset, provider: BarDataset, ours: BarDataset,
                       ex_dates: list[date]) -> dict:
    """Step in the adjustment factor at each ex-date, ours against the provider's.

    The provider also applies actions later than the window, a constant that cancels in
    each step. A step is the ratio of the median factors of the two segments it separates.
    The provider rounds prices to the cent, so the tolerance of each step is the largest
    rounding of both segments added up. An action no larger than its tolerance is counted
    as not evaluable: the comparison would not notice if it were missing.
    """
    pair = raw.bars[["timestamp", "close"]].merge(
        provider.bars[["timestamp", "close"]], on="timestamp", suffixes=("_raw", "_provider")).merge(
        ours.bars[["timestamp", "close"]], on="timestamp")
    if len(pair) != len(raw.bars) or len(pair) != len(provider.bars):
        raise ValueError("RAW y la serie ajustada del proveedor no tienen las mismas sesiones.")
    days = pair.timestamp.dt.tz_convert(mc.NY).dt.date
    segment = sum((days >= day).astype(int) for day in ex_dates) if ex_dates else pd.Series(0, index=pair.index)
    factors = pd.DataFrame({"provider": pair.close_provider / pair.close_raw, "ours": pair.close / pair.close_raw})
    medians = factors.groupby(segment).median()
    steps = medians / medians.shift(-1)
    gap = ((steps.provider / steps.ours - 1) * 1e4).iloc[:-1]
    level = factors / medians.iloc[-1]
    rounding = CENT / 2 / pair.close_provider * 1e4
    worst = rounding.groupby(segment).max()
    tolerance = (worst + worst.shift(-1)).iloc[:-1]
    size = ((1 / steps.ours - 1).abs() * 1e4).iloc[:-1]
    evaluable = size.gt(tolerance)
    detectable = (tolerance / size)[evaluable] * 100
    outside = [str(day) for day, bad in zip(ex_dates, gap.abs().gt(tolerance)) if bad]
    return {"sessions": len(pair), "ex_dates": len(ex_dates), "ex_dates_evaluable": int(evaluable.sum()),
            "smallest_detectable_error_pct_median": round(float(detectable.median()), 2) if len(detectable) else None,
            "smallest_detectable_error_pct_max": round(float(detectable.max()), 2) if len(detectable) else None,
            "step_diff_bps_max": round(float(gap.abs().max()), 3) if len(gap) else 0.0,
            "step_diff_bps_median": round(float(gap.abs().median()), 3) if len(gap) else 0.0,
            "level_diff_bps_max": round(float(((level.provider / level.ours - 1).abs() * 1e4).max()), 3),
            "ex_dates_outside_rounding": outside}


def published_check(symbol: str, ex_date: date, published: float) -> dict:
    """Listed amount and the one implied by the provider's adjusted bars, over the published one."""
    start, end = ex_date - timedelta(days=20), ex_date + timedelta(days=20)
    raw, provider = _closes(bars(symbol, start, end)), _closes(bars(symbol, start, end, "dividend"))
    factor = provider / raw
    before = factor.index < ex_date
    implied = (1 - factor[before].median() / factor[~before].median()) * raw[before].iloc[-1]
    actions = download_actions([symbol], start, end)
    listed = actions.loc[actions.ex_date.eq(ex_date) & actions.type.eq("cash_dividend"), "cash"]
    ratios = {"listed_row_over_published": round(float(listed.iloc[0] / published), 4),
              "implied_by_adjusted_bars_over_published": round(float(implied / published), 4)}
    return {"symbol": symbol, "ex_date": str(ex_date), "rows_listed": len(listed), **ratios,
            "matches_published": all(abs(value - 1) < PUBLISHED_TOLERANCE for value in ratios.values())}


def dividend_check(symbol: str, start: date = START, end: date = LAST_DAY) -> dict:
    raw, provider = bars(symbol, start, end), bars(symbol, start, end, "all")
    actions = download_actions([symbol], start, end)
    first = raw.bars.timestamp.iloc[0].tz_convert(mc.NY).date()
    used = actions.loc[actions.type.isin(["cash_dividend", "forward_split", "reverse_split"]) &
                       actions.ex_date.map(lambda d: d > first).astype(bool)]
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        ours = adjust_as_of(raw, actions, raw.meta.ingested_at, dividends=True)
        total = total_return_index(raw, actions, raw.meta.ingested_at)
    result = compare_adjustment(raw, provider, ours, sorted(set(used.ex_date)))
    growth = provider.bars.close.iloc[-1] / provider.bars.close.iloc[0]
    years = (end - start).days / 365.25
    return {"symbol": symbol, "types": {k: int(v) for k, v in actions.type.value_counts().items()}, **result,
            "total_return_vs_provider_bps_per_year": round(float(
                np.log(total.iloc[-1] / growth) / years * 1e4), 3),
            "repeated_dividend_warning": any("repetido" in str(item.message) for item in caught)}


def _closes(data: BarDataset) -> pd.Series:
    frame = data.bars
    return pd.Series(frame.close.to_numpy(), index=frame.timestamp.dt.tz_convert(mc.NY).dt.date)


def rename_check(old: str, new: str) -> dict:
    """Listed change, ``symbol_on`` and the provider's ``asof`` mapping around the change."""
    actions = download_actions([old, new], START, LAST_DAY)  # both tickers can be reused later
    change = actions.loc[actions.type.eq("name_change") & actions.symbol.eq(old) & actions.new_symbol.eq(new)]
    if len(change) != 1:
        raise ValueError(f"Se esperaba un cambio {old} a {new} y hay {len(change)}.")
    day = change.ex_date.iloc[0]
    start, end = day - timedelta(days=30), day + timedelta(days=30)
    before = mc.sessions(start, day - timedelta(days=1))[-1]
    only_new = download_actions([new], START, LAST_DAY)
    mapped = _closes(bars(new, start, end, asof=str(end)))
    literal = _closes(bars(new, start, end, asof="-"))
    earlier = [d for d in literal.index if d < day]
    former = _closes(bars(old, start, end, asof=str(before)))
    common = mapped.index.intersection(former.index)
    common = common[common < day]
    return {"change": f"{old}->{new}", "effective": str(day),
            "new_ticker_sessions_before_change": len(earlier),
            "symbol_on_ok": symbol_on(actions, new, before, end) == old and symbol_on(actions, new, day, end) == new,
            "found_asking_only_new_ticker": bool((only_new.type.eq("name_change") & only_new.symbol.eq(old)).any()),
            "sessions_mapped": len(mapped), "sessions_expected": len(mc.sessions(start, end)),
            "sessions_before_compared": len(common),
            "mapped_equals_old_ticker": bool(len(common) and np.allclose(mapped[common], former[common], rtol=0, atol=1e-9))}


def reused_ticker_check(ticker: str, former_owner: str, old: str, day: date) -> dict:
    """A ticker that belonged to another company on ``day``: mapped and literal bars differ."""
    actions = download_actions([ticker, former_owner, old], START, LAST_DAY)
    start, end = day - timedelta(days=10), day + timedelta(days=10)
    mapped, literal = _closes(bars(ticker, start, end)), _closes(bars(ticker, start, end, asof="-"))
    common = mapped.index.intersection(literal.index)
    return {"ticker": ticker, "day": str(day), "symbol_on_current_owner": symbol_on(actions, ticker, day),
            "symbol_on_former_owner": symbol_on(actions, former_owner, day),
            "sessions_mapped": len(mapped), "sessions_literal": len(literal),
            "different_companies": bool(len(common) and (mapped[common] / literal[common] - 1).abs().min() > .01)}


def run() -> dict:
    checks = []
    plan = [(f"dividendos_{s}", lambda s=s: dividend_check(s)) for s in PAYERS]
    plan += [(f"ticker_{a}_{b}", lambda a=a, b=b: rename_check(a, b)) for a, b in RENAMES]
    plan += [(f"publicado_{s}_{d}", lambda s=s, d=d, x=x: published_check(s, d, x)) for (s, d), x in PUBLISHED.items()]
    plan += [("ticker_reutilizado_META", lambda: reused_ticker_check(*REUSED))]
    for name, action in plan:
        try:
            result = {"status": "ok", **action()}
            if (result.get("ex_dates_outside_rounding") or
                    not all(result.get(key, True) for key in ("symbol_on_ok", "mapped_equals_old_ticker",
                                                              "different_companies", "matches_published"))):
                result["status"] = "differs"
        except Exception as error:
            result = {"status": "failed", "reason": getattr(error, "reason", type(error).__name__),
                      "detail": redact_secrets(str(error))[:300]}
        checks.append({"check": name, **result})
        print(f"{result['status']:>7}  {name}")
    return {"run_at": pd.Timestamp.now(tz="UTC").isoformat(), "bars_until": str(LAST_DAY),
            "http_calls": client.LIMITER.total, "checks": checks}


def main() -> int:
    report = run()
    OUT.mkdir(exist_ok=True)
    path = OUT / "corporate_actions.json"
    path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(f"Informe: {path}")
    return int(any(item["status"] != "ok" for item in report["checks"]))


if __name__ == "__main__":
    sys.exit(main())
