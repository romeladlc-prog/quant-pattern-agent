"""Immutable, content-addressed copies of the bars behind a result (issue #16).

Adapted from TalyxTerminal, Copyright 2026 the TalyxTerminal authors, licensed
under the Apache License 2.0 (third_party/TalyxTerminal/LICENSE). Source:
modules/quant/backend/freeze_store.py (digest, encoded, strip_volatile_meta,
_commit_stage, _verify_manifest), commit d24906dfe47a4798a931ce7824e06b8b2844c7d5.

Kept: SHA-256 per file, a sorted-key manifest whose hash is the identifier,
volatile timestamps outside the hash, staging plus one rename, verification on
read. Left out: SQLite index, leases, hard links, garbage collection, streams
and the Talyx SDK. Changed: files are canonical CSV instead of Parquet, whose
bytes depend on the writer version; volatile metadata is kept beside the
manifest instead of being dropped; every read re-hashes the content.

A freeze holds licensed market data. It must stay outside Git.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
from typing import Any
from uuid import uuid4

import pandas as pd

SCHEMA = 1
VOLATILE = frozenset({"fetched_at", "retrieved_at", "ingested_at", "generated_at"})
# pandas 3 parses floats exactly by default; older versions need the option.
EXACT_FLOATS = {} if int(pd.__version__.split(".")[0]) >= 3 else {"float_precision": "round_trip"}
REQUIRED_INFO = ("source", "feed", "adjustment", "timeframe")


class FreezeError(ValueError):
    """The frozen data or its manifest failed verification."""


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def encoded(value: Any) -> bytes:
    """Canonical JSON: sorted keys, no NaN, no silent conversion of types."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def strip_volatile(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: strip_volatile(v) for k, v in value.items() if k not in VOLATILE}
    if isinstance(value, list):
        return [strip_volatile(v) for v in value]
    return value


def frame_bytes(frame: pd.DataFrame) -> bytes:
    """Canonical CSV: UTC ISO timestamps and shortest exact floats.

    The index is not stored, so one that carries information is refused.
    """
    if frame.index.name is not None or not frame.index.equals(pd.RangeIndex(len(frame))):
        raise FreezeError("the index would be lost: use reset_index first")
    out = frame.copy()
    for name in out:
        if isinstance(out[name].dtype, pd.DatetimeTZDtype):
            out[name] = [None if pd.isna(t) else t.tz_convert("UTC").isoformat() for t in out[name]]
        elif pd.api.types.is_datetime64_any_dtype(out[name]):
            raise FreezeError(f"{name}: timestamps need a time zone")
    return out.to_csv(index=False, lineterminator="\n").encode("utf-8")


def write_freeze(root: Path, frames: dict[str, pd.DataFrame], info: dict) -> str:
    """Store ``frames`` and return the freeze id. Same content, same id."""
    missing = [k for k in REQUIRED_INFO if not info.get(k)]
    if missing:
        raise FreezeError("missing data description: " + ", ".join(missing))
    if not frames or any(not re.fullmatch(r"[A-Za-z0-9._-]+", n) or n.startswith(".") for n in frames):
        raise FreezeError("frames need simple file names")
    parts, blobs = [], {}
    for name in sorted(frames):
        blobs[f"{name}.csv"] = data = frame_bytes(frames[name])
        times = [c for c in frames[name] if isinstance(frames[name][c].dtype, pd.DatetimeTZDtype)]
        text = [c for c in frames[name] if pd.api.types.infer_dtype(frames[name][c]) == "string"]
        parts.append({"name": name, "file": f"{name}.csv", "sha256": digest(data),
                      "bytes": len(data), "rows": len(frames[name]), "time_columns": times,
                      "text_columns": text})
    manifest = {"schema": SCHEMA, "info": strip_volatile(info), "parts": parts}
    raw = encoded(manifest)
    freeze_id = "frz_" + digest(raw)[:32]
    root = Path(root)
    target = root/freeze_id
    if target.exists():
        read_freeze(root, freeze_id)  # an existing copy must still be intact
        return freeze_id
    stage = root/f".staging-{uuid4().hex}"
    stage.mkdir(parents=True)
    try:
        for file, data in blobs.items():
            (stage/file).write_bytes(data)
        (stage/"manifest.json").write_bytes(raw)
        (stage/"acquisition.json").write_bytes(encoded(info))
        os.replace(stage, target)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    return freeze_id


def read_freeze(root: Path, freeze_id: str) -> tuple[dict[str, pd.DataFrame], dict]:
    """Return the frames and the manifest, or raise if anything changed."""
    if not re.fullmatch(r"frz_[0-9a-f]{32}", freeze_id):
        raise FreezeError(f"invalid freeze id: {freeze_id!r}")
    folder = Path(root)/freeze_id
    try:
        raw = (folder/"manifest.json").read_bytes()
        if "frz_" + digest(raw)[:32] != freeze_id:
            raise FreezeError(f"{freeze_id}: the manifest changed")
        manifest = json.loads(raw)
        frames = {}
        for part in manifest["parts"]:
            path = folder/part["file"]
            if digest(path.read_bytes()) != part["sha256"]:
                raise FreezeError(f"{freeze_id}: {part['file']} changed")
            frame = pd.read_csv(path, dtype={c: str for c in part["text_columns"]},
                                keep_default_na=False, na_values=[""], **EXACT_FLOATS)
            for name in part["time_columns"]:
                frame[name] = pd.to_datetime(frame[name], utc=True, format="ISO8601")
            frames[part["name"]] = frame
    except FileNotFoundError as error:
        raise FreezeError(f"{freeze_id}: missing {Path(error.filename).name}") from None
    return frames, manifest
