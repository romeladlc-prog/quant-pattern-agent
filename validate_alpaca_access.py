"""Read-only check of what this Alpaca account can do (issue #10). Places no orders.

Usage: python validate_alpaca_access.py
Needs ALPACA_API_KEY, ALPACA_SECRET_KEY and ALPACA_BASE_URL in the local .env.

``data_access_results/report.json`` holds only counts, statuses and aggregate
differences, never keys or prices, so it can be quoted in an issue. RAW responses stay
in ``data_store/``. Neither folder is versioned.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from src.data import alpaca_client as client
from src.data.bar_contract import BarDataset, build_dataset
from src.data.corporate_actions import adjust_as_of, download_actions
from src.data.raw_store import DEFAULT_ROOT, save_raw
from src.security import redact_secrets
from src.structure.gaps import detect_gaps
from src.structure.swings import atr, confirmed_swings

OUT = Path("data_access_results")
FIRST_DOCUMENTED = "2016-01-04"


def compare_feeds(iex: BarDataset, sip: BarDataset) -> dict:
    """Aggregate differences over the bars both feeds have; no prices."""
    if (iex.meta.symbol, iex.meta.timeframe, iex.meta.adjustment) != (
            sip.meta.symbol, sip.meta.timeframe, sip.meta.adjustment):
        raise ValueError("Solo se comparan series del mismo activo, timeframe y ajuste.")
    pair = iex.bars.merge(sip.bars, on="timestamp", suffixes=("_iex", "_sip"))
    out = {"symbol": iex.meta.symbol, "timeframe": iex.meta.timeframe, "bars_iex": len(iex.bars),
           "bars_sip": len(sip.bars), "bars_common": len(pair)}
    if pair.empty:
        return out
    for column in ("open", "high", "low", "close"):
        gap = (pair[f"{column}_iex"] / pair[f"{column}_sip"] - 1).abs() * 1e4
        out[f"{column}_diff_bps_median"] = round(float(gap.median()), 3)
        out[f"{column}_diff_bps_p95"] = round(float(gap.quantile(.95)), 3)
    out["volume_iex_over_sip_median"] = round(float(
        (pair.volume_iex / pair.volume_sip.replace(0, np.nan)).median()), 5)
    frames = {name: data.bars.loc[data.bars.timestamp.isin(pair.timestamp)].reset_index(drop=True)
              for name, data in (("iex", iex), ("sip", sip))}
    ratio = atr(frames["iex"]) / atr(frames["sip"]).replace(0, np.nan)
    out["atr14_ratio_median"] = round(float(ratio.median()), 5) if ratio.notna().any() else None
    pivots = {}
    for name, frame in frames.items():
        gaps = detect_gaps(frame)
        out[f"gaps_{name}"] = int(gaps.state.eq("unfilled_gap").sum()) if len(gaps) else 0
        swings = confirmed_swings(frame)
        pivots[name] = set(zip(swings.timestamp, swings.type)) if len(swings) else set()
        out[f"pivots_{name}"] = len(pivots[name])
    union = pivots["iex"] | pivots["sip"]
    out["pivots_jaccard"] = round(len(pivots["iex"] & pivots["sip"]) / len(union), 4) if union else None
    return out


def fetch(symbol, start, end, timeframe, feed, store: Path | None, adjustment="raw") -> BarDataset:
    raw = client.download_raw_bars(symbol, start, end, timeframe, feed, adjustment)
    attrs = dict(raw.attrs)
    if store is not None:
        save_raw(raw, {"symbol": symbol, "timeframe": timeframe, "feed": feed, "adjustment": adjustment,
                       "start": start.isoformat(), "end": attrs["end"], "ingested_at": attrs["ingested_at"]}, store)
    return build_dataset(raw, symbol=symbol, start=start, end=attrs["end"], timeframe=timeframe, feed=feed,
                         adjustment=adjustment, ingested_at=attrs["ingested_at"])


def split_check(symbol: str, start, end, store) -> dict:
    """Our split adjustment from RAW against the provider's own, over the same window."""
    raw = fetch(symbol, start, end, "1Day", "sip", store)
    provider = fetch(symbol, start, end, "1Day", "sip", store, "split")
    actions = download_actions([symbol], start.date(), end.date())
    splits = actions.loc[actions.type.isin(["forward_split", "reverse_split"])]
    ours = adjust_as_of(raw, actions, raw.meta.ingested_at)
    pair = ours.bars.merge(provider.bars, on="timestamp", suffixes=("", "_provider"))
    worst = {name: data.bars.close.pct_change().abs().max() for name, data in
             (("raw", raw), ("adjusted", ours))}
    return {"symbol": symbol, "splits": [f"{r.ex_date} x{r.split_ratio:g}" for r in splits.itertuples()],
            "bars_raw": len(raw.bars), "bars_common": len(pair),
            "max_close_diff_bps_vs_provider": round(float(
                ((pair.close / pair.close_provider - 1).abs() * 1e4).max()), 3),
            "max_abs_daily_return_raw": round(float(worst["raw"]), 4),
            "max_abs_daily_return_adjusted": round(float(worst["adjusted"]), 4)}


def recent_sip(symbol: str, now: pd.Timestamp) -> dict:
    """Ask for SIP inside the restricted window; Basic is expected to refuse it."""
    from alpaca.data.enums import DataFeed
    from alpaca.data.requests import StockBarsRequest
    key, secret = client._settings()
    request = StockBarsRequest(symbol_or_symbols=symbol, timeframe=client._alpaca_timeframe("15Min"),
                               start=(now - pd.Timedelta(hours=1)).to_pydatetime(),
                               end=now.to_pydatetime(), feed=DataFeed.SIP)
    try:
        client.throttled(client.StockHistoricalDataClient(key, secret)).get_stock_bars(request)
    except Exception as error:
        refused = client.access_error(error, "SIP reciente")
        if refused.reason != "feed_not_permitted":
            raise refused from None
        return {"recent_sip": "refused", "http_status": refused.status}
    return {"recent_sip": "allowed"}


def run(symbols, now: pd.Timestamp, store: Path | None) -> dict:
    checks: list[dict] = []

    def check(name, action):
        before = client.LIMITER.total
        try:
            result = {"status": "ok", **action()}
        except Exception as error:
            result = {"status": "failed", "reason": getattr(error, "reason", type(error).__name__),
                      "http_status": getattr(error, "status", None), "detail": redact_secrets(str(error))[:300]}
        checks.append({"check": name, **result, "http_calls": client.LIMITER.total - before})
        print(f"{result['status']:>6}  {name}")
        return result["status"] == "ok"

    end = now.normalize() - pd.Timedelta(days=30)
    daily, intraday = end - pd.Timedelta(days=730), end - pd.Timedelta(days=60)

    def depth():
        first = pd.Timestamp(FIRST_DOCUMENTED, tz="UTC")
        data = fetch(symbols[0], first - pd.Timedelta(days=30), first + pd.Timedelta(days=60), "1Day", "sip", store)
        return {"first_daily_bar": str(data.bars.timestamp.min().date()), "bars": len(data.bars)}

    def pages():
        first = end - pd.Timedelta(days=1100)
        data = client.download_raw_bars(symbols[0], first, end, "15Min", "sip")
        return {"rows": len(data), "duplicated": int(data.index.duplicated().sum())}

    def compare(symbol, timeframe, start):
        def action():
            pair = [fetch(symbol, start, end, timeframe, feed, store) for feed in ("iex", "sip")]
            return {**compare_feeds(*pair), "missing_sessions_iex": len(pair[0].meta.missing_sessions),
                    "missing_sessions_sip": len(pair[1].meta.missing_sessions)}
        return action

    if check("sip_historico", lambda: {"bars": len(fetch(symbols[0], end - pd.Timedelta(days=20), end,
                                                         "1Day", "sip", store).bars)}):
        check("sip_ultimos_15_min", lambda: recent_sip(symbols[0], now))
        check("profundidad_sip", depth)
        check("paginacion_15min", pages)
        for symbol in symbols:
            check(f"iex_vs_sip_1Day_{symbol}", compare(symbol, "1Day", daily))
            check(f"iex_vs_sip_15Min_{symbol}", compare(symbol, "15Min", intraday))
        for symbol in ("NVDA", "AVGO"):
            check(f"split_2024_{symbol}", lambda symbol=symbol: split_check(
                symbol, pd.Timestamp("2024-05-01", tz="UTC"), pd.Timestamp("2024-08-30", tz="UTC"), store))
    else:
        check("iex_historico", lambda: {"bars": len(fetch(symbols[0], end - pd.Timedelta(days=20), end,
                                                          "1Day", "iex", store).bars)})
    return {"run_at": now.isoformat(), "http_calls": client.LIMITER.total, "checks": checks}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--symbols", nargs="+", default=["SPY", "NVDA", "AVGO"])
    parser.add_argument("--no-store", action="store_true", help="no guardar RAW en data_store/")
    args = parser.parse_args()
    report = run(args.symbols, pd.Timestamp.now(tz="UTC"), None if args.no_store else DEFAULT_ROOT)
    OUT.mkdir(exist_ok=True)
    (OUT / "report.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    failed = [item["check"] for item in report["checks"] if item["status"] != "ok"]
    print(f"Informe: {OUT / 'report.json'}. Fallos: {failed or 'ninguno'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
