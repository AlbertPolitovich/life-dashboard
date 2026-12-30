"""Wife calendar storage: live file outside deploy dir, repo snapshot fallback.

Live (prod): /var/lib/life-dashboard/wife_calendar.json
Previous:    /var/lib/life-dashboard/wife_calendar.prev.json  (exactly one)
Override:    WIFE_CALENDAR_DIR
Fallback:    api/data/wife_calendar.json
No DB.
"""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

MSK = timezone(timedelta(hours=3))
MAX_BACKUP_BYTES = 5 * 1024 * 1024
LIVE_NAME = "wife_calendar.json"
PREV_NAME = "wife_calendar.prev.json"
REPO_SNAPSHOT = Path(__file__).resolve().parent / "data" / "wife_calendar.json"
DEFAULT_LIVE_DIR = Path("/var/lib/life-dashboard")


class CalendarImportError(ValueError):
    """Bad backup or undo that cannot run. Message is safe to show in the UI."""

    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def live_dir() -> Path:
    env = (os.getenv("WIFE_CALENDAR_DIR") or "").strip()
    if env:
        return Path(env)
    return DEFAULT_LIVE_DIR


def live_path() -> Path:
    return live_dir() / LIVE_NAME


def prev_path() -> Path:
    return live_dir() / PREV_NAME


def _read_json_file(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return None
    return raw


def _active_read_path() -> Path | None:
    live = live_path()
    if live.is_file():
        return live
    if REPO_SNAPSHOT.is_file():
        return REPO_SNAPSHOT
    return None


def date_range(events: list[dict[str, Any]]) -> tuple[str | None, str | None]:
    dates: list[str] = []
    for ev in events:
        start = ev.get("date")
        end = ev.get("endDate") or start
        if start:
            dates.append(str(start))
        if end:
            dates.append(str(end))
    if not dates:
        return None, None
    return min(dates), max(dates)


def _decorate(raw: dict[str, Any], *, storage: str) -> dict[str, Any]:
    events = raw.get("events") if isinstance(raw.get("events"), list) else []
    raw = dict(raw)
    raw.setdefault("ok", True)
    raw["events"] = events
    raw.setdefault("eventCount", len(events))
    raw["empty"] = not bool(events)
    date_from, date_to = date_range(events)
    raw["dateFrom"] = date_from
    raw["dateTo"] = date_to
    raw["canUndo"] = prev_path().is_file()
    raw["storage"] = storage
    return raw


@lru_cache(maxsize=4)
def _load_cached(path_str: str, mtime_ns: int, prev_mtime_ns: int, storage: str) -> dict[str, Any]:
    del mtime_ns, prev_mtime_ns
    raw = _read_json_file(Path(path_str))
    if raw is None:
        return {
            "ok": False,
            "error": "Некорректный файл календаря",
            "events": [],
            "eventCount": 0,
            "empty": True,
            "canUndo": prev_path().is_file(),
            "storage": storage,
        }
    return _decorate(raw, storage=storage)


def _bust_cache() -> None:
    _load_cached.cache_clear()


def load_wife_calendar() -> dict[str, Any]:
    """Live file first, then repo snapshot. Cache keyed by path + mtime."""
    live = live_path()
    if live.is_file():
        path = live
        storage = "live"
    elif REPO_SNAPSHOT.is_file():
        path = REPO_SNAPSHOT
        storage = "repo"
    else:
        return {
            "ok": True,
            "timezone": "Europe/Moscow",
            "importedAt": None,
            "source": None,
            "eventCount": 0,
            "events": [],
            "empty": True,
            "dateFrom": None,
            "dateTo": None,
            "canUndo": prev_path().is_file(),
            "storage": "empty",
        }
    try:
        mtime_ns = path.stat().st_mtime_ns
    except FileNotFoundError:
        mtime_ns = 0
    try:
        prev_mtime_ns = prev_path().stat().st_mtime_ns
    except FileNotFoundError:
        prev_mtime_ns = 0
    return dict(_load_cached(str(path), mtime_ns, prev_mtime_ns, storage))


def build_wife_calendar_payload() -> dict[str, Any]:
    return load_wife_calendar()


def _start_ms(event: dict[str, Any], index: int) -> int:
    if "startTime" not in event or event.get("startTime") in (None, ""):
        raise CalendarImportError(f"Нет времени начала у события {index + 1}")
    value = event.get("startTime")
    if isinstance(value, bool):
        raise CalendarImportError(f"Нет времени начала у события {index + 1}")
    try:
        return int(value)
    except (TypeError, ValueError):
        raise CalendarImportError(f"Нет времени начала у события {index + 1}") from None


def _end_ms(event: dict[str, Any], start_ms: int, index: int) -> int:
    if "endTime" not in event or event.get("endTime") in (None, ""):
        return start_ms
    value = event.get("endTime")
    if isinstance(value, bool):
        raise CalendarImportError(f"Некорректное время окончания у события {index + 1}")
    try:
        return int(value)
    except (TypeError, ValueError):
        raise CalendarImportError(f"Некорректное время окончания у события {index + 1}") from None


def normalize(raw: dict[str, Any], source_name: str) -> dict[str, Any]:
    """Same conversion as scripts/import_wife_calendar.py (Moscow / all-day dates)."""
    events_out: list[dict[str, Any]] = []
    for i, e in enumerate(raw.get("events") or []):
        st_ms = _start_ms(e, i)
        et_ms = _end_ms(e, st_ms, i)
        all_day = bool(e.get("isAllDay"))
        color = (e.get("color") or {}).get("hex") or "cccccc"
        if not str(color).startswith("#"):
            color = f"#{color}"
        try:
            st_utc = datetime.fromtimestamp(st_ms / 1000, tz=timezone.utc)
            et_utc = datetime.fromtimestamp(et_ms / 1000, tz=timezone.utc)
        except (OverflowError, OSError, ValueError):
            raise CalendarImportError(f"Некорректное время у события {i + 1}") from None
        if all_day:
            date = st_utc.date().isoformat()
            end_date = et_utc.date().isoformat()
            start_iso = end_iso = start_hm = end_hm = None
        else:
            st_msk = st_utc.astimezone(MSK)
            et_msk = et_utc.astimezone(MSK)
            date = st_msk.date().isoformat()
            end_date = et_msk.date().isoformat()
            start_iso = st_msk.isoformat()
            end_iso = et_msk.isoformat()
            start_hm = st_msk.strftime("%H:%M")
            end_hm = et_msk.strftime("%H:%M")
        events_out.append(
            {
                "id": e.get("id"),
                "title": (e.get("title") or "").strip() or "Без названия",
                "allDay": all_day,
                "date": date,
                "endDate": end_date,
                "start": start_iso,
                "end": end_iso,
                "startHm": start_hm,
                "endHm": end_hm,
                "color": str(color).lower(),
            }
        )

    events_out.sort(
        key=lambda ev: (
            ev["date"],
            0 if ev["allDay"] else 1,
            ev.get("startHm") or "",
            ev["title"].lower(),
        )
    )
    return {
        "ok": True,
        "timezone": "Europe/Moscow",
        "importedAt": datetime.now(MSK).isoformat(timespec="seconds"),
        "source": {
            "app": raw.get("app"),
            "appVersion": raw.get("appVersion"),
            "formatVersion": raw.get("formatVersion"),
            "platform": raw.get("platform"),
            "exportedAt": raw.get("exportedAt"),
            "file": source_name,
        },
        "eventCount": len(events_out),
        "events": events_out,
    }


def parse_backup_bytes(data: bytes, source_name: str) -> dict[str, Any]:
    if len(data) > MAX_BACKUP_BYTES:
        raise CalendarImportError("Файл слишком большой")
    if not data.strip():
        raise CalendarImportError("Пустой файл")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise CalendarImportError("Файл не читается как текст JSON") from None
    try:
        raw = json.loads(text)
    except json.JSONDecodeError:
        raise CalendarImportError("Это не JSON") from None
    return validate_and_normalize(raw, source_name)


def validate_and_normalize(raw: Any, source_name: str) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise CalendarImportError("Ожидался backup My Calendar")
    if "events" not in raw or not isinstance(raw.get("events"), list):
        raise CalendarImportError("В файле нет списка событий")
    events = raw["events"]
    if len(events) == 0:
        raise CalendarImportError("В файле нет событий")
    for i, event in enumerate(events):
        if not isinstance(event, dict):
            raise CalendarImportError(f"Событие {i + 1} записано неверно")
        _start_ms(event, i)
        _end_ms(event, 0, i)
    return normalize(raw, source_name)


def _atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except FileNotFoundError:
            pass
        raise
    try:
        dir_fd = os.open(str(path.parent), os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError:
        pass


def _payload_bytes(payload: dict[str, Any]) -> bytes:
    clean = {
        key: payload[key]
        for key in ("ok", "timezone", "importedAt", "source", "eventCount", "events")
        if key in payload
    }
    return (json.dumps(clean, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def _rotate_previous() -> None:
    src = _active_read_path()
    if src is None or not src.is_file():
        return
    _atomic_write_bytes(prev_path(), src.read_bytes())


def replace_from_backup_bytes(data: bytes, source_name: str) -> dict[str, Any]:
    payload = parse_backup_bytes(data, source_name)
    try:
        live_dir().mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise CalendarImportError("Нельзя сохранить календарь на сервере") from exc
    _rotate_previous()
    _atomic_write_bytes(live_path(), _payload_bytes(payload))
    _bust_cache()
    return load_wife_calendar()


def import_backup_file(path: Path, source_name: str | None = None) -> dict[str, Any]:
    if not path.is_file():
        raise CalendarImportError(f"Файл не найден: {path}")
    size = path.stat().st_size
    if size > MAX_BACKUP_BYTES:
        raise CalendarImportError("Файл слишком большой")
    return replace_from_backup_bytes(path.read_bytes(), source_name or path.name)


def undo_wife_calendar() -> dict[str, Any]:
    prev = prev_path()
    if not prev.is_file():
        raise CalendarImportError("Нет прошлого календаря")
    prev_bytes = prev.read_bytes()
    live = live_path()
    if live.is_file():
        current_bytes = live.read_bytes()
    elif REPO_SNAPSHOT.is_file():
        current_bytes = REPO_SNAPSHOT.read_bytes()
    else:
        current_bytes = None
    try:
        live_dir().mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise CalendarImportError("Нельзя сохранить календарь на сервере") from exc
    _atomic_write_bytes(live, prev_bytes)
    if current_bytes is not None:
        _atomic_write_bytes(prev, current_bytes)
    else:
        try:
            prev.unlink()
        except FileNotFoundError:
            pass
    _bust_cache()
    return load_wife_calendar()
