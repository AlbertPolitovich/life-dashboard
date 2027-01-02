#!/usr/bin/env python3
"""Normalize My Calendar backup JSON → live wife calendar file (full replace).

Usage:
  python3 scripts/import_wife_calendar.py /path/to/backup_mycalendar_….json

Times: timed events → Europe/Moscow; all-day → calendar date from UTC midnight.
Writes the live file (WIFE_CALENDAR_DIR or /var/lib/life-dashboard), keeps one
previous copy, and does not need a DB. The API reads the live file first and
falls back to api/data/wife_calendar.json.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "api"))

from wife_calendar_store import (  # noqa: E402
    CalendarImportError,
    import_backup_file,
    live_path,
    parse_backup_bytes,
    replace_from_backup_bytes,
    _atomic_write_bytes,
    _payload_bytes,
    _bust_cache,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path, help="My Calendar backup JSON")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help=f"Output path (default: live file {live_path()})",
    )
    args = parser.parse_args()
    if not args.backup.is_file():
        print(f"File not found: {args.backup}", file=sys.stderr)
        return 1
    try:
        if args.output is None:
            payload = import_backup_file(args.backup)
            out = live_path()
        else:
            data = args.backup.read_bytes()
            payload = parse_backup_bytes(data, args.backup.name)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            _atomic_write_bytes(args.output, _payload_bytes(payload))
            _bust_cache()
            out = args.output
    except CalendarImportError as exc:
        print(exc.message, file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"Cannot write calendar: {exc}", file=sys.stderr)
        return 1
    print(f"Wrote {out} ({payload['eventCount']} events)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
