"""Local read-only HTTP API for the viewer. Only this computer can reach it.

Run: ``python -m src.viewer.api`` (needs requirements-viewer.txt). sip and iex need the
Alpaca keys in the local .env; the keys never reach the browser. Market data stays in
memory and is never replaced by fixtures: a failed download is an error.
"""
from __future__ import annotations

import argparse
from collections import OrderedDict
from concurrent.futures import Future, ProcessPoolExecutor
import multiprocessing
import os
from pathlib import Path
from threading import Lock

import pandas as pd
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import fixtures, market
from .contract import SCHEMA_VERSION, TIMEFRAMES
from .snapshot import SnapshotError, synthetic_snapshot

DIST = Path(__file__).resolve().parents[2]/"poc"/"visual"/"dist"
CACHE_SIZE = 64


class SnapshotService:
    """Runs the engine outside the server process, once per context."""

    def __init__(self, workers: int | None = None):
        # One engine per core: without this each worker opens a BLAS thread per core and they fight.
        for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
            os.environ.setdefault(name, "1")
        # spawn: forking a process that already runs server threads can deadlock.
        self._pool = ProcessPoolExecutor(workers or max(1, (os.cpu_count() or 2)-1),
                                         mp_context=multiprocessing.get_context("spawn"))
        self._cache: OrderedDict[tuple, Future] = OrderedDict()
        self._lock = Lock()

    def synthetic(self, ticker: str, timeframe: str, as_of: pd.Timestamp | None = None) -> Future:
        return self._once((ticker, timeframe, as_of), synthetic_snapshot, ticker, timeframe, as_of)

    def market(self, data: market.Download, ticker: str, timeframe: str, feed: str,
               as_of: pd.Timestamp | None = None) -> Future:
        return self._once((ticker, timeframe, as_of, feed, data.ingested_at), market.market_snapshot, data, timeframe, as_of)

    def _once(self, key: tuple, work, *args) -> Future:
        with self._lock:
            future = self._cache.get(key)
            if future is None or (future.done() and future.exception() is not None):
                future = self._cache[key] = self._pool.submit(work, *args)
            self._cache.move_to_end(key)
            while len(self._cache) > CACHE_SIZE:
                self._cache.popitem(last=False)
        return future

    def close(self) -> None:
        self._pool.shutdown(cancel_futures=True)


def _parse_as_of(value: str | None) -> pd.Timestamp | None:
    if value is None:
        return None
    try:
        stamp = pd.Timestamp(value)
    except ValueError:
        stamp = pd.NaT
    if stamp is pd.NaT or stamp.tzinfo is None:
        raise SnapshotError("invalid_as_of", "as_of debe ser ISO 8601 con zona horaria.", 422)
    return stamp.tz_convert("UTC")


def create_app(service: SnapshotService, dist: Path = DIST, data: market.MarketData | None = None) -> FastAPI:
    app = FastAPI(title="Quant viewer API", version=SCHEMA_VERSION)
    # Another site cannot reach licensed data through a name that resolves to this machine.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    data = data or market.MarketData()

    @app.exception_handler(SnapshotError)
    async def failed(_: Request, error: SnapshotError):
        return JSONResponse({"error": {"code": error.code, "message": error.message}}, error.status)

    @app.get("/api/v1/contexts")
    def contexts():
        reason = "Faltan las claves de Alpaca en el archivo .env" if market.missing_keys() else None
        return {"schema_version": SCHEMA_VERSION, "timeframes": list(TIMEFRAMES), "sessions": ["regular"],
                "feeds": [{"id": "synthetic", "available": True, "reason": None, "tickers": list(fixtures.TICKERS)},
                          *({"id": feed, "available": reason is None, "reason": reason, "tickers": list(market.TICKERS)}
                            for feed in market.FEEDS)],
                "as_of_max": int(fixtures.last_available_at().timestamp())}

    @app.get("/api/v1/snapshot")
    def snapshot(ticker: str, timeframe: str, feed: str = "synthetic", session: str = "regular",
                 as_of: str | None = None):
        if feed != "synthetic" and feed not in market.FEEDS:
            raise SnapshotError("feed_unavailable", f"El feed {feed} no existe.", 404)
        if session != "regular":
            raise SnapshotError("unknown_context", "Solo se cubre la sesión regular.", 404)
        known = fixtures.TICKERS if feed == "synthetic" else market.TICKERS
        if ticker not in known or timeframe not in TIMEFRAMES:
            raise SnapshotError("unknown_context", f"No hay datos para {ticker} {timeframe} en {feed}.", 404)
        stamp = _parse_as_of(as_of)
        if feed == "synthetic":
            future = service.synthetic(ticker, timeframe, stamp)
        elif market.missing_keys():
            raise SnapshotError("feed_unavailable", "Faltan las claves de Alpaca en el archivo .env.", 404)
        else:
            download = data.get(ticker, feed, stamp)
            future = service.market(download, ticker, timeframe, feed, stamp)
            if stamp is None:  # the engine takes seconds, so the other timeframes start now
                for other in TIMEFRAMES:
                    service.market(download, ticker, other, feed)
        return JSONResponse(future.result(), headers={"Cache-Control": "no-store"})

    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="viewer")
    return app


def main() -> None:
    import uvicorn
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    service = SnapshotService()
    # With keys the viewer opens on market data, and this work would only delay it.
    for timeframe in ("1Day", "1Hour", "4Hour", "1Week") if market.missing_keys() else ():
        for ticker in fixtures.TICKERS:
            service.synthetic(ticker, timeframe)
    try:
        uvicorn.run(create_app(service), host="127.0.0.1", port=args.port, log_level="warning")
    finally:
        service.close()


if __name__ == "__main__":
    main()
