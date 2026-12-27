"""Local read-only HTTP API for the viewer. Binds to localhost by default.

Run: ``python -m src.viewer.api`` (needs requirements-viewer.txt). It holds no
credentials and only serves synthetic fixtures; iex and sip answer 404 until
#10-#12 provide an approved source. No market data is ever replaced by fixtures.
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

from . import fixtures
from .contract import FEEDS, SCHEMA_VERSION, TIMEFRAMES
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

    def submit(self, ticker: str, timeframe: str, as_of: pd.Timestamp | None = None) -> Future:
        key = (ticker, timeframe, as_of)
        with self._lock:
            future = self._cache.get(key)
            if future is None or (future.done() and future.exception() is not None):
                future = self._cache[key] = self._pool.submit(synthetic_snapshot, ticker, timeframe, as_of)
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


def create_app(service: SnapshotService, dist: Path = DIST) -> FastAPI:
    app = FastAPI(title="Quant viewer API", version=SCHEMA_VERSION)

    @app.exception_handler(SnapshotError)
    async def failed(_: Request, error: SnapshotError):
        return JSONResponse({"error": {"code": error.code, "message": error.message}}, error.status)

    @app.get("/api/v1/contexts")
    def contexts():
        return {"schema_version": SCHEMA_VERSION, "tickers": list(fixtures.TICKERS), "timeframes": list(TIMEFRAMES),
                "sessions": ["regular"], "adjustments": ["none"],
                "feeds": [{"id": feed, "available": feed == "synthetic",
                           "reason": None if feed == "synthetic" else "Pendiente de #10, #11 y #12"}
                          for feed in FEEDS],
                "as_of_max": int(fixtures.last_available_at().timestamp())}

    @app.get("/api/v1/snapshot")
    def snapshot(ticker: str, timeframe: str, feed: str = "synthetic", session: str = "regular",
                 adjustment: str = "none", as_of: str | None = None):
        if feed != "synthetic":
            raise SnapshotError("feed_unavailable", f"El feed {feed} todavía no está conectado.", 404)
        if session != "regular" or adjustment != "none":
            raise SnapshotError("unknown_context", "Los fixtures solo cubren sesión regular sin ajustes.", 404)
        if ticker not in fixtures.TICKERS or timeframe not in TIMEFRAMES:
            raise SnapshotError("unknown_context", f"No hay fixture para {ticker} {timeframe}.", 404)
        return JSONResponse(service.submit(ticker, timeframe, _parse_as_of(as_of)).result(),
                            headers={"Cache-Control": "no-store"})

    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="viewer")
    return app


def main() -> None:
    import uvicorn
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    service = SnapshotService()
    for timeframe in ("1Day", "1Hour", "4Hour", "1Week"):  # default view first
        for ticker in fixtures.TICKERS:
            service.submit(ticker, timeframe)
    try:
        uvicorn.run(create_app(service), host=args.host, port=args.port, log_level="warning")
    finally:
        service.close()


if __name__ == "__main__":
    main()
