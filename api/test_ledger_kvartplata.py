"""Кварплата в Ledger: платёж месяца M показывается за M−1."""

import unittest
from datetime import date

from ledger_read import attribute_kvartplata_months


def pay(day, amount, label="Кварплата", note=None, pid=0):
    return {"id": pid, "tx_date": date.fromisoformat(day), "amount": amount, "label": label, "note": note}


class KvartplataMonthTests(unittest.TestCase):
    def test_each_payment_counts_for_previous_month(self):
        got = attribute_kvartplata_months(
            [pay("2026-03-15", 7876), pay("2026-04-15", 9439), pay("2026-05-15", 11350)]
        )
        self.assertEqual(got, [("2026-02", 7876.0), ("2026-03", 9439.0), ("2026-04", 11350.0)])

    def test_january_payment_goes_to_previous_december(self):
        got = attribute_kvartplata_months([pay("2026-01-20", 2702), pay("2027-01-10", 10500)])
        self.assertEqual(got, [("2025-12", 2702.0), ("2026-12", 10500.0)])

    def test_advance_payment_in_same_month_stays_in_that_month(self):
        got = attribute_kvartplata_months(
            [
                pay("2026-11-08", 10400, pid=1),
                pay("2026-12-08", 10600, pid=2),
                pay("2026-12-27", 10500, pid=3),
            ]
        )
        self.assertEqual(got, [("2026-10", 10400.0), ("2026-11", 10600.0), ("2026-12", 10500.0)])

    def test_after_advance_next_payment_takes_next_free_month(self):
        got = attribute_kvartplata_months(
            [pay("2026-12-08", 10600), pay("2026-12-27", 10500), pay("2027-02-10", 9900)]
        )
        self.assertEqual([m for m, _ in got], ["2026-11", "2026-12", "2027-01"])

    def test_explicit_month_in_label_or_note_wins(self):
        got = attribute_kvartplata_months(
            [
                pay("2026-12-05", 5000, label="вода за ноябрь"),
                pay("2026-12-06", 5600, label=None, note="свет за ноябрь"),
                pay("2026-12-27", 10500, label="за декабрь"),
                pay("2027-01-03", 9000, label="за декабрь"),
                pay("2026-05-10", 100, label="за май"),
                pay("2026-04-10", 200, label="за март"),
            ]
        )
        self.assertEqual(
            got,
            [
                ("2026-03", 200.0),
                ("2026-05", 100.0),
                ("2026-11", 5000.0),
                ("2026-11", 5600.0),
                ("2026-12", 10500.0),
                ("2026-12", 9000.0),
            ],
        )

    def test_never_shown_later_than_payment_month(self):
        got = attribute_kvartplata_months(
            [pay("2026-12-01", 1), pay("2026-12-02", 1), pay("2026-12-03", 1)]
        )
        self.assertEqual([m for m, _ in got], ["2026-11", "2026-12", "2026-12"])


if __name__ == "__main__":
    unittest.main()
