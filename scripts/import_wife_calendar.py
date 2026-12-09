#!/usr/bin/env python3
"""Normalize My Calendar backup JSON → api/data/wife_calendar.json (full replace).

Usage:
  python3 scripts/import_wife_calendar.py /path/to/backup_mycalendar_….json

Times: timed events → Europe/Moscow; all-day → calendar date from UTC midnight.
No DB. Redeploy after replace so Selectel picks up the file.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "api" / "data" / "wife_calendar.json"
MSK = timezone(timedelta(hours=3))


def normalize(raw: dict, source_name: str) -> dict:
    events_out: list[dict] = []
    for e in raw.get("events") or []:
        st_ms = int(e["startTime"])
        et_ms = int(e.get("endTime") or e["startTime"])
        all_day = bool(e.get("isAllDay"))
        color = (e.get("color") or {}).get("hex") or "cccccc"
        if not str(color).startswith("#"):
            color = f"#{color}"
        st_utc = datetime.fromtimestamp(st_ms / 1000, tz=timezone.utc)
        et_utc = datetime.fromtimestamp(et_ms / 1000, tz=timezone.utc)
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path, help="My Calendar backup JSON")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=OUT,
        help=f"Output path (default: {OUT})",
    )
    args = parser.parse_args()
    if not args.backup.is_file():
        print(f"File not found: {args.backup}", file=sys.stderr)
        return 1
    raw = json.loads(args.backup.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or "events" not in raw:
        print("Expected My Calendar backup with top-level events[]", file=sys.stderr)
        return 1
    payload = normalize(raw, args.backup.name)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {args.output} ({payload['eventCount']} events)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
