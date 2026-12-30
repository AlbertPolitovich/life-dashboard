"""Wife calendar backup validation, replace, and undo (no DB)."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

import wife_calendar_store as store


def _event(**overrides):
    base = {
        "id": "e1",
        "title": "Маникюр",
        "startTime": 1798434912932,
        "endTime": 1798438512932,
        "isAllDay": False,
        "color": {"hex": "ffa8b1"},
    }
    base.update(overrides)
    return base


def _backup(events):
    return {
        "formatVersion": 1,
        "appVersion": "2.1.0",
        "exportedAt": 1798434912932,
        "events": events,
        "platform": "iOS",
        "app": "MyCalendar",
    }


class WifeCalendarStoreTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.live_dir = Path(self._tmp.name)
        self._old_dir = os.environ.get("WIFE_CALENDAR_DIR")
        os.environ["WIFE_CALENDAR_DIR"] = str(self.live_dir)
        store._bust_cache()
        self.repo_before = store.REPO_SNAPSHOT.read_bytes() if store.REPO_SNAPSHOT.is_file() else None

    def tearDown(self):
        if self._old_dir is None:
            os.environ.pop("WIFE_CALENDAR_DIR", None)
        else:
            os.environ["WIFE_CALENDAR_DIR"] = self._old_dir
        store._bust_cache()
        self._tmp.cleanup()
        if self.repo_before is not None:
            self.assertEqual(store.REPO_SNAPSHOT.read_bytes(), self.repo_before)

    def test_reject_bad_json(self):
        with self.assertRaises(store.CalendarImportError) as ctx:
            store.parse_backup_bytes(b"{not json", "bad.json")
        self.assertIn("JSON", ctx.exception.message)
        self.assertFalse(store.live_path().exists())

    def test_reject_missing_events(self):
        raw = json.dumps({"formatVersion": 1}).encode("utf-8")
        with self.assertRaises(store.CalendarImportError) as ctx:
            store.parse_backup_bytes(raw, "no-events.json")
        self.assertIn("списка событий", ctx.exception.message)

    def test_reject_missing_start_time(self):
        raw = json.dumps(_backup([_event(startTime=None)])).encode("utf-8")
        with self.assertRaises(store.CalendarImportError) as ctx:
            store.parse_backup_bytes(raw, "no-start.json")
        self.assertIn("времени начала", ctx.exception.message)

    def test_reject_empty_events(self):
        raw = json.dumps(_backup([])).encode("utf-8")
        with self.assertRaises(store.CalendarImportError) as ctx:
            store.parse_backup_bytes(raw, "empty.json")
        self.assertIn("нет событий", ctx.exception.message)

    def test_reject_oversized(self):
        data = b"{" + (b"a" * (store.MAX_BACKUP_BYTES + 10))
        with self.assertRaises(store.CalendarImportError) as ctx:
            store.parse_backup_bytes(data, "huge.json")
        self.assertIn("большой", ctx.exception.message)

    def test_bad_upload_leaves_calendar(self):
        first = json.dumps(_backup([_event(id="keep")])).encode("utf-8")
        store.replace_from_backup_bytes(first, "first.json")
        before = store.live_path().read_bytes()
        with self.assertRaises(store.CalendarImportError):
            store.replace_from_backup_bytes(b"nope", "bad.json")
        self.assertEqual(store.live_path().read_bytes(), before)
        self.assertEqual(store.load_wife_calendar()["eventCount"], 1)

    def test_replace_writes_live_and_one_previous(self):
        current = store.load_wife_calendar()
        self.assertGreaterEqual(current["eventCount"], 1)
        self.assertEqual(current["storage"], "repo")

        first = json.dumps(_backup([_event(id="one", title="Первый")])).encode("utf-8")
        after_first = store.replace_from_backup_bytes(first, "first.json")
        self.assertEqual(after_first["storage"], "live")
        self.assertEqual(after_first["eventCount"], 1)
        self.assertEqual(after_first["events"][0]["title"], "Первый")
        self.assertTrue(after_first["canUndo"])
        self.assertTrue(store.prev_path().is_file())
        prev_first = json.loads(store.prev_path().read_text(encoding="utf-8"))
        self.assertEqual(prev_first["eventCount"], current["eventCount"])

        second = json.dumps(
            _backup([_event(id="two", title="Второй"), _event(id="three", title="Третий")])
        ).encode("utf-8")
        after_second = store.replace_from_backup_bytes(second, "second.json")
        self.assertEqual(after_second["eventCount"], 2)
        prev_second = json.loads(store.prev_path().read_text(encoding="utf-8"))
        self.assertEqual(prev_second["eventCount"], 1)
        self.assertEqual(prev_second["events"][0]["title"], "Первый")
        extras = [p.name for p in self.live_dir.iterdir() if p.name.endswith(".tmp")]
        self.assertEqual(extras, [])

    def test_undo_restores_previous(self):
        first = json.dumps(_backup([_event(id="one", title="Первый")])).encode("utf-8")
        store.replace_from_backup_bytes(first, "first.json")
        second = json.dumps(_backup([_event(id="two", title="Второй")])).encode("utf-8")
        store.replace_from_backup_bytes(second, "second.json")
        restored = store.undo_wife_calendar()
        self.assertEqual(restored["eventCount"], 1)
        self.assertEqual(restored["events"][0]["title"], "Первый")
        self.assertTrue(restored["canUndo"])
        again = store.undo_wife_calendar()
        self.assertEqual(again["events"][0]["title"], "Второй")

    def test_undo_without_previous(self):
        with self.assertRaises(store.CalendarImportError) as ctx:
            store.undo_wife_calendar()
        self.assertIn("прошлого", ctx.exception.message)

    def test_normalize_matches_sample_shape(self):
        payload = store.validate_and_normalize(_backup([_event()]), "sample.json")
        ev = payload["events"][0]
        self.assertEqual(ev["title"], "Маникюр")
        self.assertFalse(ev["allDay"])
        self.assertTrue(ev["startHm"])
        self.assertEqual(ev["color"], "#ffa8b1")
        self.assertEqual(payload["timezone"], "Europe/Moscow")


if __name__ == "__main__":
    unittest.main()
