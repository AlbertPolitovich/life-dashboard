"""Проверки отделения банковского остатка от погашения тела кредита."""

import unittest
from datetime import date

from unittest.mock import patch

from ledger_mortgage import SAPRONOVO_RATE_PCT, bank_paid_payment_nos
from ledger_read import (
    build_mortgage_progress,
    classify_mortgage_allocation,
    compute_mortgage_principal_state,
    is_mortgage_ancillary,
    is_mortgage_monthly_payment,
)
from ledger_write import _parse_item


def payment(day, amount=1040):
    return {"txDate": day, "amount": amount}


def schedule_row(no, day, total, interest, balance):
    return {
        "paymentNo": no,
        "dueDate": day,
        "paymentTotal": total,
        "principalPart": total - interest,
        "interestPart": interest,
        "balanceAfter": balance,
    }


class MortgageBalanceTests(unittest.TestCase):
    schedule = [
        schedule_row(1, "2026-10-15", 0, 0, 100000),
        schedule_row(2, "2026-11-15", 1000, 509.59, 99509.59),
        schedule_row(3, "2026-12-15", 1000, 490.73, 99000.32),
        schedule_row(4, "2027-01-15", 1000, 504.49, 98504.81),
    ]

    def compute(self, day, **changes):
        opts = {
            "principal_initial": 100000,
            "loan_start_date": date(2026, 10, 15),
            "schedule": self.schedule,
            "monthly_payments": [payment("2026-11-13")],
            "bank_rate_pct": SAPRONOVO_RATE_PCT,
            "principal_override": 99787.67,
            "principal_override_as_of": date(2026, 12, 2),
            "as_of": date.fromisoformat(day),
        }
        return compute_mortgage_principal_state(**(opts | changes))

    def test_snapshot_and_daily_interest_do_not_change_principal_progress(self):
        for day, interest, total in [("2026-12-02", 278.08, 99787.67), ("2026-12-03", 294.44, 99804.03)]:
            with self.subTest(day=day):
                result = self.compute(day)
                self.assertEqual(result["outstandingBalance"], total)
                self.assertEqual(result["accruedInterest"], interest)
                self.assertEqual(result["principalRemaining"], 99509.59)
                self.assertEqual(result["principalPaid"], 490.41)
                self.assertEqual(result["progressPct"], 0.49)
                self.assertTrue(result["usedBalanceOverride"])
                self.assertFalse(result["principalEstimated"])

    def test_early_transfer_debits_on_payment_date_not_schedule_day(self):
        """После снимка банка перевод 12–14-го списывает остаток в день оплаты, не 15-го."""
        payments = [payment("2026-11-13"), payment("2026-12-13")]
        on_pay = self.compute("2026-12-13", monthly_payments=payments)
        self.assertEqual(on_pay["outstandingBalance"], 98967.61)
        self.assertEqual(on_pay["principalRemaining"], 98967.61)
        self.assertEqual(on_pay["paymentDetails"][-1]["applied"], 1000)
        self.assertEqual(on_pay["paymentDetails"][-1]["debitDate"], "2026-12-13")
        self.assertFalse(on_pay["paymentDetails"][-1]["isPending"])
        self.assertEqual(on_pay["lastMatchedPaymentNo"], 3)
        self.assertEqual(bank_paid_payment_nos(self.schedule, payments, date(2026, 12, 13)), {2, 3})

        two_days_later = self.compute("2026-12-15", monthly_payments=payments)
        self.assertEqual(two_days_later["principalRemaining"], 98967.61)
        self.assertEqual(two_days_later["outstandingBalance"], 99000.15)
        self.assertTrue(two_days_later["usedBalanceOverride"])
        self.assertEqual(two_days_later["paymentDetails"][-1]["applied"], 1000)
        self.assertEqual(two_days_later["paymentDetails"][-1]["earlyExtra"], 0)
        self.assertEqual(bank_paid_payment_nos(self.schedule, payments, date(2026, 12, 15)), {2, 3})

    def test_transfer_already_on_account_when_balance_is_taken(self):
        # Снимок в день перевода (≥ даты перевода) → списание по графику 15-го, как у банка.
        result = self.compute(
            "2026-12-15",
            monthly_payments=[payment("2026-11-13"), payment("2026-12-13")],
            principal_override=99967.61,
            principal_override_as_of=date(2026, 12, 13),
        )
        self.assertEqual(result["outstandingBalance"], 99000.32)
        self.assertTrue(result["usedBalanceOverride"])

    def test_booked_transfers_pay_interest_first_and_do_not_exceed_installment(self):
        transfers = [payment("2026-11-13"), payment("2026-12-13", 500), payment("2026-12-14", 600)]
        result = self.compute("2026-12-15", monthly_payments=transfers)
        first, second = result["paymentDetails"][-2:]
        self.assertEqual(first["interestApplied"], 458.02)
        self.assertEqual(second["applied"], 500)
        self.assertEqual(result["principalRemaining"], 98983.96)

    def test_incomplete_installment_remains_unpaid_in_schedule(self):
        transfers = [payment("2026-11-13"), payment("2026-12-13", 500)]
        result = self.compute("2026-12-15", monthly_payments=transfers)
        self.assertEqual(result["lastMatchedPaymentNo"], 2)
        self.assertEqual(result["principalRemaining"], 99467.61)
        self.assertEqual(bank_paid_payment_nos(self.schedule, transfers, date(2026, 12, 15)), {2})
    def test_new_balance_is_authoritative_even_if_reported_amount_differs_from_replay(self):
        state = self.compute("2026-12-02", principal_override=97000)
        self.assertEqual(state["outstandingBalance"], 97000)
        self.assertAlmostEqual(state["outstandingBalance"], state["principalRemaining"] + state["accruedInterest"])
        self.assertTrue(state["principalEstimated"])
        next_day = self.compute("2026-12-03", principal_override=97000)
        self.assertEqual(state["principalRemaining"], next_day["principalRemaining"])
        self.assertGreater(next_day["outstandingBalance"], state["outstandingBalance"])

    def test_confirmed_early_principal_is_applied_once_on_its_date(self):
        result = self.compute(
            "2026-12-06",
            principal_initial=200000, loan_start_date=date(2026, 12, 1),
            schedule=[], monthly_payments=[],
            principal_override=199998.61, principal_override_as_of=date(2026, 12, 4),
            extra_payments=[
                {"date": "2026-12-03", "amount": 100, "mode": "term"},
                {"date": "2026-12-04", "amount": 1000, "mode": "snapshot"},
                {"amount": 1000, "mode": "term"},
                {"date": "2026-12-05", "amount": 200, "mode": "term"},
                {"date": "2026-12-10", "amount": 1000, "mode": "term"},
            ],
        )
        self.assertFalse(result["principalEstimated"])
        self.assertEqual(result["earlyPrincipalTotal"], 300)
        self.assertEqual(result["principalRemaining"], 199700)
        self.assertEqual(result["outstandingBalance"], 199864.30)

    def test_leap_year_interest_uses_actual_number_of_days(self):
        result = self.compute(
            "2028-01-02", principal_initial=1000000, loan_start_date=date(2027, 12, 30),
            schedule=[], monthly_payments=[], principal_override=None,
        )
        self.assertEqual(result["accruedInterest"], 492.25)

    def test_zero_snapshot_means_paid_in_full(self):
        result = self.compute("2026-12-03", principal_override=0)
        self.assertTrue(result["usedBalanceOverride"])
        self.assertEqual(result["outstandingBalance"], 0)
        self.assertEqual(result["progressPct"], 100)

    def test_legacy_undated_principal_override_keeps_old_meaning(self):
        result = self.compute("2026-12-02", principal_override=99000, principal_override_as_of=None)
        self.assertTrue(result["usedBalanceOverride"])
        self.assertEqual(result["principalRemaining"], 99000)
        self.assertNotIn("outstandingBalance", result)

    def test_payment_label_with_yo_and_ancillary_costs(self):
        self.assertTrue(is_mortgage_monthly_payment("Платёж", 500))
        self.assertFalse(is_mortgage_monthly_payment("Страховка", 64000))

    def test_mortgage_sub_bucket_classifies_insurance_without_keyword_in_label(self):
        self.assertEqual(classify_mortgage_allocation(None, 24000, "insurance"), "insurance")
        self.assertEqual(classify_mortgage_allocation("СОГАЗ полис", 65000, "insurance"), "insurance")
        self.assertTrue(is_mortgage_ancillary(None, "insurance"))
        self.assertFalse(is_mortgage_monthly_payment("СОГАЗ полис", 65000, "insurance"))
        self.assertTrue(is_mortgage_monthly_payment("Перевод", 5000, "payment"))
        self.assertFalse(is_mortgage_ancillary("Страховка в комменте", "payment"))

    def test_parse_item_persists_mortgage_kind_into_sub_bucket_and_default_label(self):
        asset = {"id": 1, "kind": "apartment", "slug": "sapronovo", "name": "Сапроново", "is_active": True}
        with patch("ledger_write.get_asset", return_value=asset):
            parsed, err = _parse_item(
                None,
                {
                    "assetId": 1,
                    "bucket": "mortgage",
                    "amount": 18500,
                    "txDate": "2026-12-01",
                    "mortgageKind": "insurance",
                },
            )
            self.assertIsNone(err)
            self.assertEqual(parsed["sub_bucket"], "insurance")
            self.assertEqual(parsed["label"], "страховка")

            parsed_custom, err_custom = _parse_item(
                None,
                {
                    "assetId": 1,
                    "bucket": "mortgage",
                    "amount": 18500,
                    "txDate": "2026-12-01",
                    "mortgageKind": "insurance",
                    "label": "СОГАЗ",
                },
            )
            self.assertIsNone(err_custom)
            self.assertEqual(parsed_custom["sub_bucket"], "insurance")
            self.assertEqual(parsed_custom["label"], "СОГАЗ")

            _, err_bad = _parse_item(
                None,
                {
                    "assetId": 1,
                    "bucket": "mortgage",
                    "amount": 18500,
                    "txDate": "2026-12-01",
                    "mortgageKind": "unknown_kind",
                },
            )
            self.assertIsNotNone(err_bad)

    def test_build_mortgage_progress_counts_insurance_by_year_from_sub_bucket_and_legacy_label(self):
        asset = {
            "id": 1,
            "kind": "apartment",
            "slug": "sapronovo",
            "name": "Сапроново",
            "is_active": True,
            "sort_order": 1,
            "purchase_odometer_km": None,
            "purchase_date": None,
            "current_odometer_km": None,
        }
        cfg = {
            "asset_id": 1,
            "principal_initial": 100000,
            "down_payment": 20000,
            "annual_rate_pct": 6.0,
            "loan_start_date": date(2025, 1, 15),
            "extra_payments_json": [],
            "principal_remaining_override": None,
            "principal_remaining_as_of": None,
            "monthly_payment": 1000,
            "updated_at": None,
        }
        allocs = [
            {"tx_date": date(2025, 5, 10), "amount": 20000, "label": "страховка", "sub_bucket": None},
            {"tx_date": date(2026, 5, 12), "amount": 18500, "label": None, "sub_bucket": "insurance"},
            {"tx_date": date(2026, 6, 1), "amount": 4500, "label": "СОГАЗ жизнь", "sub_bucket": "insurance"},
        ]

        class _FakeResult:
            def fetchone(self):
                return cfg

        class _FakeConn:
            def execute(self, *_args, **_kwargs):
                return _FakeResult()

        with (
            patch("ledger_read.get_asset", return_value=asset),
            patch("ledger_read.load_mortgage_schedule_rows", return_value=self.schedule),
            patch("ledger_read._mortgage_allocations", return_value=allocs),
        ):
            progress = build_mortgage_progress(_FakeConn(), 1, as_of=date(2026, 12, 3))

        self.assertTrue(progress["ok"])
        self.assertEqual(progress["ancillaryBreakdown"]["insurance"], 43000.0)
        self.assertEqual(
            progress["insuranceByYear"],
            [
                {"year": 2025, "total": 20000.0},
                {"year": 2026, "total": 23000.0},
            ],
        )
