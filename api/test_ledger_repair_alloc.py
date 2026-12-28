"""Ремонт Сапроново: категории и распределение из Inbox без дублей."""

import unittest
from unittest.mock import patch

from ledger_common import normalize_apartment_sub_bucket
from ledger_write import _parse_item, _plan_finance_linked_items

ASSET = {"id": 1, "kind": "apartment", "slug": "sapronovo", "name": "Сапроново", "is_active": True}


class _Result:
    def __init__(self, one=None, many=None):
        self._one = one
        self._many = many or []

    def fetchone(self):
        return self._one

    def fetchall(self):
        return self._many


class FakeConn:
    """finance_transactions + ledger_allocations в памяти (только запросы плана)."""

    def __init__(self, tx_amounts, allocations):
        self.tx_amounts = tx_amounts
        self.allocations = allocations

    def execute(self, sql, params):
        if "FROM finance_transactions" in sql:
            amount = self.tx_amounts.get(params[0])
            return _Result({"amount": amount} if amount is not None else None)
        if "SUM(amount)" in sql:
            total = sum(a["amount"] for a in self.allocations if a["ft"] == params[0])
            return _Result({"total": total})
        ft_id, asset_id, amount = params
        ids = [
            {"id": a["id"]}
            for a in sorted(self.allocations, key=lambda a: -a["id"])
            if a["ft"] == ft_id and a["asset"] == asset_id and float(a["amount"]) == float(amount)
        ]
        return _Result(many=ids)


def item(ft, amount, bucket="repair"):
    return {"finance_transaction_id": ft, "asset_id": 1, "amount": amount, "bucket": bucket}


class RepairSubBucketTests(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_apartment_sub_bucket("repair", "plumbing"), (True, "plumbing"))
        self.assertEqual(normalize_apartment_sub_bucket("repair", "Furniture"), (True, "furniture"))
        self.assertEqual(normalize_apartment_sub_bucket("repair", ""), (True, None))
        self.assertEqual(normalize_apartment_sub_bucket("repair", "misc"), (True, None))
        self.assertEqual(normalize_apartment_sub_bucket("misc", "plumbing"), (True, None))
        self.assertEqual(normalize_apartment_sub_bucket("mortgage", "insurance"), (False, None))

    def test_parse_item_cleans_repair_and_misc_sub_bucket(self):
        base = {"assetId": 1, "amount": 500, "txDate": "2026-12-01"}
        with patch("ledger_write.get_asset", return_value=ASSET):
            parsed, err = _parse_item(None, {**base, "bucket": "misc", "subBucket": "plumbing"})
            self.assertIsNone(err)
            self.assertIsNone(parsed["sub_bucket"])
            parsed, _ = _parse_item(None, {**base, "bucket": "repair", "subBucket": "appliances"})
            self.assertEqual(parsed["sub_bucket"], "appliances")
            parsed, _ = _parse_item(None, {**base, "bucket": "repair"})
            self.assertIsNone(parsed["sub_bucket"])


class AllocationPlanTests(unittest.TestCase):
    def test_new_transaction_inserts(self):
        conn = FakeConn({10: 6500}, [])
        self.assertEqual(_plan_finance_linked_items(conn, [item(10, 6500)]), ([None], None))

    def test_repeat_post_updates_existing_row(self):
        conn = FakeConn({10: 6500}, [{"id": 7, "ft": 10, "asset": 1, "amount": 6500}])
        self.assertEqual(_plan_finance_linked_items(conn, [item(10, 6500, "misc")]), ([7], None))

    def test_split_inserts_while_remaining_then_updates(self):
        conn = FakeConn({10: 161}, [{"id": 7, "ft": 10, "asset": 1, "amount": 100}])
        self.assertEqual(_plan_finance_linked_items(conn, [item(10, 61, "misc")]), ([None], None))
        conn.allocations.append({"id": 8, "ft": 10, "asset": 1, "amount": 61})
        self.assertEqual(_plan_finance_linked_items(conn, [item(10, 61)]), ([8], None))

    def test_over_amount_without_matching_row_fails(self):
        conn = FakeConn({10: 161}, [{"id": 7, "ft": 10, "asset": 1, "amount": 161}])
        plan, err = _plan_finance_linked_items(conn, [item(10, 500)])
        self.assertEqual(plan, [])
        self.assertIsNotNone(err)

    def test_batch_does_not_claim_same_row_twice(self):
        conn = FakeConn({10: 100}, [{"id": 7, "ft": 10, "asset": 1, "amount": 100}])
        plan, err = _plan_finance_linked_items(conn, [item(10, 100), item(10, 100)])
        self.assertEqual(plan, [])
        self.assertIsNotNone(err)

    def test_manual_item_without_transaction_inserts(self):
        conn = FakeConn({}, [])
        self.assertEqual(_plan_finance_linked_items(conn, [item(None, 50)]), ([None], None))


if __name__ == "__main__":
    unittest.main()
