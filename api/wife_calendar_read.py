"""Read-only wife calendar from api/data/wife_calendar.json (no DB)."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA_PATH = Path(__file__).resolve().parent / "data" / "wife_calendar.json"


@lru_cache(maxsize=1)
def _load_cached(mtime_ns: int) -> dict[str, Any]:
    del mtime_ns  # key only — bust cache when file mtime changes
    if not DATA_PATH.is_file():
        return {
            "ok": True,
            "timezone": "Europe/Moscow",
            "importedAt": None,
            "source": None,
            "eventCount": 0,
            "events": [],
            "empty": True,
        }
    raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return {"ok": False, "error": "Некорректный файл календаря", "events": []}
    raw.setdefault("ok", True)
    raw.setdefault("events", [])
    raw.setdefault("eventCount", len(raw.get("events") or []))
    raw["empty"] = not bool(raw.get("events"))
    return raw


def load_wife_calendar() -> dict[str, Any]:
    """Full replace snapshot. Cache keyed by mtime so redeploy/import refreshes."""
    try:
        mtime_ns = DATA_PATH.stat().st_mtime_ns
    except FileNotFoundError:
        mtime_ns = 0
    return dict(_load_cached(mtime_ns))


def build_wife_calendar_payload() -> dict[str, Any]:
    return load_wife_calendar()
