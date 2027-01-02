"""Напоминания: ежемесячный повтор только при repeat_monthly."""

import unittest
from datetime import date

from finance_common import reminder_due_on, reminder_to_api


def rem(**kwargs):
    row = {
        "id": 1,
        "day_of_month": 15,
        "due_date": date(2026, 12, 15),
        "repeat_monthly": True,
        "label": "Ипотека",
        "amount_hint": None,
        "is_active": True,
        "category_id": None,
    }
    row.update(kwargs)
    return row


class ReminderDueOnTests(unittest.TestCase):
    def test_existing_monthly_keeps_repeating_after_due_date(self):
        due = reminder_due_on(rem(repeat_monthly=True), date(2027, 1, 2))
        self.assertEqual(due, date(2027, 1, 15))

    def test_missing_flag_defaults_to_monthly(self):
        row = rem()
        del row["repeat_monthly"]
        due = reminder_due_on(row, date(2027, 1, 2))
        self.assertEqual(due, date(2027, 1, 15))

    def test_one_shot_shows_on_its_date(self):
        due = reminder_due_on(
            rem(due_date=date(2027, 1, 5), day_of_month=5, repeat_monthly=False),
            date(2027, 1, 2),
        )
        self.assertEqual(due, date(2027, 1, 5))

    def test_one_shot_does_not_return_next_month(self):
        due = reminder_due_on(
            rem(due_date=date(2026, 12, 15), repeat_monthly=False),
            date(2027, 1, 2),
        )
        self.assertIsNone(due)

    def test_checked_repeat_uses_stored_future_date(self):
        due = reminder_due_on(
            rem(due_date=date(2027, 3, 11), day_of_month=11, repeat_monthly=True),
            date(2027, 1, 2),
        )
        self.assertEqual(due, date(2027, 3, 11))

    def test_api_exposes_repeat_flag_and_stored_date(self):
        payload = reminder_to_api(
            rem(due_date=date(2026, 12, 15), repeat_monthly=False),
            date(2027, 1, 2),
        )
        self.assertFalse(payload["repeatMonthly"])
        self.assertIsNone(payload["dueDate"])
        self.assertEqual(payload["storedDueDate"], "2026-12-15")


if __name__ == "__main__":
    unittest.main()
