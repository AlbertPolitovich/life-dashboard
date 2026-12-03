"""Проверки отделения банковского остатка от погашения тела кредита."""

import unittest
from datetime import date

from ledger_mortgage import SAPRONOVO_RATE_PCT, bank_paid_payment_nos
from ledger_read import compute_mortgage_principal_state, is_mortgage_monthly_payment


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

    def test_early_transfer_waits_until_due_date(self):
        payments = [payment("2026-11-13"), payment("2026-12-13")]
        before = self.compute("2026-12-13", monthly_payments=payments)
        self.assertEqual(before["outstandingBalance"], 99967.61)
        self.assertEqual(before["paymentDetails"][-1]["applied"], 0)
        self.assertTrue(before["paymentDetails"][-1]["isPending"])
        self.assertEqual(bank_paid_payment_nos(self.schedule, payments, date(2026, 12, 13)), {2})

        due = self.compute("2026-12-15", monthly_payments=payments)
        self.assertEqual(due["outstandingBalance"], 99000.32)
        self.assertEqual(due["principalRemaining"], 99000.32)
        self.assertTrue(due["usedBalanceOverride"])
        self.assertEqual(due["paymentDetails"][-1]["applied"], 1000)
        self.assertEqual(due["paymentDetails"][-1]["earlyExtra"], 0)
        self.assertEqual(bank_paid_payment_nos(self.schedule, payments, date(2026, 12, 15)), {2, 3})

    def test_transfer_already_on_account_when_balance_is_taken(self):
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
        self.assertEqual(first["interestApplied"], 490.73)
        self.assertEqual(second["applied"], 500)
        self.assertEqual(result["principalRemaining"], 99000.32)

    def test_incomplete_installment_remains_unpaid_in_schedule(self):
        transfers = [payment("2026-11-13"), payment("2026-12-13", 500)]
        result = self.compute("2026-12-15", monthly_payments=transfers)
        self.assertEqual(result["lastMatchedPaymentNo"], 2)
        self.assertEqual(result["principalRemaining"], 99500.32)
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
