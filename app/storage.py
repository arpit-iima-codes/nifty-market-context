"""Persistence layer for the latest market-context document.

File mode (default, local dev):
  - Latest:  <DATA_DIR>/latest_market_context.json  (atomic write via .tmp + os.replace)
  - History: <DATA_DIR>/history.jsonl               (append-only, one JSON line per publish)

Redis mode (production):
  Set REDIS_URL env var to enable.  Key "market_context:latest" holds the JSON string.
  History is appended to Redis list "market_context:history".

## Production note — persistent disk required
Most PaaS platforms (Render, Railway, Fly.io) use ephemeral filesystems that are wiped on
every redeploy.  If you use file mode in production you MUST attach a persistent volume and
set DATA_DIR to point at it, e.g.:
  - Render: create a Disk, mount at /data, set DATA_DIR=/data
  - Railway: attach a Volume, mount at /data, set DATA_DIR=/data
  - Fly.io:  create a Volume, mount at /data in fly.toml, set DATA_DIR=/data
Alternatively, set REDIS_URL to a managed Redis instance (e.g. Upstash, Redis Cloud) and
the filesystem is bypassed entirely.
"""
from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

load_dotenv()

_DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
_LATEST_FILE = _DATA_DIR / "latest_market_context.json"
_HISTORY_FILE = _DATA_DIR / "history.jsonl"
_REDIS_URL = os.getenv("REDIS_URL", "")


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _ensure_data_dir() -> None:
    _DATA_DIR.mkdir(parents=True, exist_ok=True)


def _now_utc_iso() -> str:
    return datetime.now(tz=timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# File backend
# ---------------------------------------------------------------------------

def _file_get_latest() -> dict[str, Any] | None:
    if not _LATEST_FILE.exists():
        return None
    try:
        return json.loads(_LATEST_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def _file_save_latest(payload: dict[str, Any]) -> None:
    _ensure_data_dir()
    received_at = _now_utc_iso()
    payload = {**payload, "published_at": received_at}
    data = json.dumps(payload, ensure_ascii=False, default=str)
    # Atomic write: write to sibling .tmp, then os.replace (POSIX-atomic, works on Windows too)
    fd, tmp_path = tempfile.mkstemp(dir=_DATA_DIR, prefix=".tmp_latest_")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(data)
        os.replace(tmp_path, _LATEST_FILE)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise

    # Append to history log
    record = {"received_at": received_at, "payload": payload}
    with _HISTORY_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")


# ---------------------------------------------------------------------------
# Redis backend (optional — only imported when REDIS_URL is set)
# ---------------------------------------------------------------------------

_REDIS_KEY_LATEST = "market_context:latest"
_REDIS_KEY_HISTORY = "market_context:history"


def _get_redis_client():
    try:
        import redis  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "redis-py is required when REDIS_URL is set. "
            "Install with: uv add redis  or  pip install redis"
        ) from exc
    return redis.from_url(_REDIS_URL, decode_responses=True)


def _redis_get_latest() -> dict[str, Any] | None:
    client = _get_redis_client()
    raw = client.get(_REDIS_KEY_LATEST)
    if raw is None:
        return None
    return json.loads(raw)


def _redis_save_latest(payload: dict[str, Any]) -> None:
    client = _get_redis_client()
    received_at = _now_utc_iso()
    payload = {**payload, "published_at": received_at}
    data = json.dumps(payload, ensure_ascii=False, default=str)
    client.set(_REDIS_KEY_LATEST, data)
    record = {"received_at": received_at, "payload": payload}
    client.rpush(_REDIS_KEY_HISTORY, json.dumps(record, ensure_ascii=False, default=str))


# ---------------------------------------------------------------------------
# File backend — history
# ---------------------------------------------------------------------------

def _file_get_history_meta() -> list[dict[str, Any]]:
    if not _HISTORY_FILE.exists():
        return []
    entries = []
    for i, line in enumerate(_HISTORY_FILE.read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        record = json.loads(line)
        p = record["payload"]
        entries.append({
            "index": i,
            "received_at": record["received_at"],
            "session": p.get("session"),
            "overall_bias_label": p.get("overall_bias_label"),
            "market": p.get("market", "NIFTY50"),
        })
    return list(reversed(entries))


def _file_get_history_entry(index: int) -> dict[str, Any] | None:
    if not _HISTORY_FILE.exists():
        return None
    lines = [l for l in _HISTORY_FILE.read_text(encoding="utf-8").splitlines() if l.strip()]
    if index < 0 or index >= len(lines):
        return None
    return json.loads(lines[index])["payload"]


# ---------------------------------------------------------------------------
# Redis backend — history
# ---------------------------------------------------------------------------

def _redis_get_history_meta() -> list[dict[str, Any]]:
    client = _get_redis_client()
    raw_entries = client.lrange(_REDIS_KEY_HISTORY, 0, -1)
    result = []
    for i, raw in enumerate(raw_entries):
        record = json.loads(raw)
        p = record["payload"]
        result.append({
            "index": i,
            "received_at": record["received_at"],
            "session": p.get("session"),
            "overall_bias_label": p.get("overall_bias_label"),
            "market": p.get("market", "NIFTY50"),
        })
    return list(reversed(result))


def _redis_get_history_entry(index: int) -> dict[str, Any] | None:
    client = _get_redis_client()
    entries = client.lrange(_REDIS_KEY_HISTORY, index, index)
    if not entries:
        return None
    return json.loads(entries[0])["payload"]


# ---------------------------------------------------------------------------
# Public API — dispatch to the right backend
# ---------------------------------------------------------------------------

def get_latest() -> dict[str, Any] | None:
    """Return the latest published context document, or None if never published."""
    if _REDIS_URL:
        return _redis_get_latest()
    return _file_get_latest()


def save_latest(payload: dict[str, Any]) -> None:
    """Persist the new context document (atomic) and append to history."""
    if _REDIS_URL:
        _redis_save_latest(payload)
    else:
        _file_save_latest(payload)


def get_history_meta() -> list[dict[str, Any]]:
    """Return summary list for all history entries, newest first."""
    if _REDIS_URL:
        return _redis_get_history_meta()
    return _file_get_history_meta()


def get_history_entry(index: int) -> dict[str, Any] | None:
    """Return the full payload for history entry at position index (0 = oldest)."""
    if _REDIS_URL:
        return _redis_get_history_entry(index)
    return _file_get_history_entry(index)
