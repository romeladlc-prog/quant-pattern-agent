"""Local, write-once storage of provider responses, named by their request.

Provider data stays on this machine: ``data_store/`` is in .gitignore and must not be
published. A new download that differs is a new file; nothing is overwritten.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pandas as pd

DEFAULT_ROOT = Path(__file__).resolve().parents[2] / "data_store"


def _identity(request: dict) -> str:
    return hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()[:16]


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save_raw(raw: pd.DataFrame, request: dict, root: Path = DEFAULT_ROOT) -> Path:
    """Write the response and its manifest; return the manifest path.

    ``request`` holds symbol, timeframe, feed, adjustment, start, end and ingested_at.
    """
    required = {"symbol", "timeframe", "feed", "adjustment", "start", "end", "ingested_at"}
    if missing := required - set(request):
        raise ValueError(f"Manifiesto incompleto: faltan {sorted(missing)}.")
    request = {key: None if value is None else str(value) for key, value in request.items()}
    identity = _identity(request)
    folder = root / request["feed"] / request["adjustment"] / request["symbol"] / request["timeframe"]
    folder.mkdir(parents=True, exist_ok=True)
    data, manifest = folder / f"{identity}.parquet", folder / f"{identity}.json"
    if manifest.exists():
        raise FileExistsError(f"Ya existe {manifest.name}; RAW no se sobrescribe.")
    frame = raw.copy()
    frame.attrs = {}
    temporary = data.with_suffix(".tmp")
    frame.to_parquet(temporary)
    os.replace(temporary, data)
    payload = {"request": request, "rows": len(raw), "file": data.name, "sha256": _digest(data)}
    temporary = manifest.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(temporary, manifest)
    return manifest


def load_raw(manifest: Path) -> tuple[pd.DataFrame, dict]:
    """Read a stored response after checking its request and its hash.

    This catches accidental edits, not someone who rewrites and renames both files.
    """
    payload = json.loads(Path(manifest).read_text(encoding="utf-8"))
    if _identity(payload["request"]) != Path(manifest).stem:
        raise ValueError(f"La petición de {Path(manifest).name} fue modificada.")
    data = Path(manifest).with_name(payload["file"])
    if _digest(data) != payload["sha256"]:
        raise ValueError(f"{data.name} no coincide con su manifiesto.")
    return pd.read_parquet(data), payload["request"]
