"""Dead-simple TTL file cache for live API responses.

Only the eBay Browse API calls go through here — deep links are just string
building, so there's nothing to cache. Keyed JSON on disk; good enough for a
personal tool. Honors a TTL so stale prices expire.
"""

from __future__ import annotations
import json
import os
import time

CACHE_FILE = os.path.join(os.path.dirname(__file__), "responses.cache")
DEFAULT_TTL = 3600  # seconds


def _load() -> dict:
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, ValueError):
        return {}


def _save(data: dict) -> None:
    tmp = CACHE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    os.replace(tmp, CACHE_FILE)  # atomic-ish, avoids torn reads


def key(*parts) -> str:
    """Build a stable string key from any JSON-able parts."""
    return json.dumps(parts, sort_keys=True, default=str)


def get(k: str, ttl: int = DEFAULT_TTL):
    """Return cached value if present and younger than ttl, else None."""
    entry = _load().get(k)
    if not entry:
        return None
    if time.time() - entry["ts"] > ttl:
        return None
    return entry["data"]


def set(k: str, value) -> None:
    data = _load()
    data[k] = {"ts": time.time(), "data": value}
    _save(data)


def clear() -> None:
    try:
        os.remove(CACHE_FILE)
    except FileNotFoundError:
        pass
