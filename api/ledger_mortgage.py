"""Расчёт ипотеки Сапроново от банковского остатка с процентами."""

from __future__ import annotations

from calendar import isleap
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Iterator
from zoneinfo import ZoneInfo

SAPRONOVO_RATE_PCT = Decimal("6")  # Номинальная ставка, не ПСК из конфига.
ZERO = Decimal(0)
CENT = Decimal("0.01")


def mortgage_today() -> date:
    return datetime.now(ZoneInfo("Europe/Moscow")).date()


def _decimal(value: Any) -> Decimal:
    return Decimal(str(value)) if value is not None else ZERO


def _money(amount: Decimal) -> Decimal:
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def _date(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _day_fractions(start: date, end: date) -> Iterator[tuple[int, Decimal]]:
    # День начала периода не включён, день списания включён; 365/366 по году.
    while start < end:
        year = (start + timedelta(days=1)).year
        through = min(end, date(year, 12, 31))
        yield year, Decimal((through - start).days) / (366 if isleap(year) else 365)
        start = through


@dataclass(frozen=True)
class _MonthlyTransfer:
    transfer_date: date
    debit_date: date
    due_date: date
    plan: dict[str, Any]
    transferred: Decimal
    payable: Decimal
    fully_funded: bool


def _monthly_transfers(
    schedule: list[dict[str, Any]], payments: list[dict[str, Any]], as_of: date
) -> Iterator[_MonthlyTransfer]:
    by_month: dict[str, tuple[date, dict[str, Any]]] = {}
    for row in schedule:
        due_date = _date(row["dueDate"])
        if due_date and row["paymentTotal"] > 0:
            by_month.setdefault(due_date.isoformat()[:7], (due_date, row))

    funded: dict[int, Decimal] = {}
    for item in sorted(payments, key=lambda row: str(row["txDate"])):
        transferred = _decimal(item["amount"])
        tx_date = _date(item["txDate"])
        if tx_date is None or tx_date > as_of or transferred <= 0:
            continue
        match = by_month.get(tx_date.isoformat()[:7])
        if not match:
            continue
        due, plan = match
        no, planned = plan["paymentNo"], _decimal(plan["paymentTotal"])
        already_funded = funded.get(no, ZERO)
        payable = min(transferred, planned - already_funded)
        funded[no] = already_funded + payable
        # debit_date заполняется в replay_bank_mortgage (факт после снимка / график до него).
        yield _MonthlyTransfer(tx_date, tx_date, due, plan, transferred, payable, funded[no] == planned)


def _mortgage_apply_date(transfer: _MonthlyTransfer, snapshot_date: date | None) -> date:
    """После снимка банка — день перевода; до/в день снимка — день графика, чтобы снимок не ломался."""
    if snapshot_date is not None and transfer.transfer_date <= snapshot_date:
        return max(transfer.due_date, transfer.transfer_date)
    return transfer.transfer_date


def bank_paid_payment_nos(
    schedule: list[dict[str, Any]], payments: list[dict[str, Any]], as_of: date
) -> set[int]:
    # Оплачен по факту перевода (уже отфильтрован as_of в _monthly_transfers).
    return {
        row.plan["paymentNo"]
        for row in _monthly_transfers(schedule, payments, as_of)
        if row.fully_funded
    }


@dataclass
class _Balance:
    principal: Decimal
    rate: Decimal
    accrued_through: date
    period_start: date
    by_year: dict[int, Decimal] = field(default_factory=dict)
    carry: Decimal = ZERO

    def _add_interest(self, principal: Decimal, start: date, end: date) -> None:
        for year, fraction in _day_fractions(start, end):
            self.by_year[year] = self.by_year.get(year, ZERO) + principal * self.rate * fraction

    def accrue_to(self, day: date) -> None:
        self._add_interest(self.principal, self.accrued_through, day)
        self.accrued_through = day

    @property
    def interest(self) -> Decimal:
        return max(ZERO, self.carry + sum(_money(part) for part in self.by_year.values()))

    def reconcile(self, total: Decimal) -> bool:
        """Банк даёт сумму, но не разбивку: уточняем тело с учётом уже набежавших процентов."""
        delta = total - self.principal - self.interest
        if not delta:
            return False
        if not total:
            self.principal = self.carry = ZERO
            self.by_year.clear()
            return False
        factor = self.rate * sum(part for _, part in _day_fractions(self.period_start, self.accrued_through))
        principal = min(total, max(ZERO, self.principal + _money(delta / (1 + factor))))
        self._add_interest(principal - self.principal, self.period_start, self.accrued_through)
        self.principal = principal
        # Не округляем заново при каждом чтении. Остаток на дату снимка должен совпасть до копейки.
        self.carry = total - principal - sum(_money(part) for part in self.by_year.values())
        return True

    def debit(self, amount: Decimal, interest: Decimal) -> tuple[Decimal, Decimal]:
        interest_paid = min(amount, interest)
        principal_paid = min(self.principal, amount - interest_paid)
        self.principal -= principal_paid
        self.carry = interest - interest_paid
        self.by_year.clear()
        self.period_start = self.accrued_through
        return interest_paid, principal_paid


def replay_bank_mortgage(
    *,
    principal_initial: float,
    start_date: date,
    rate_pct: Decimal,
    schedule: list[dict[str, Any]],
    monthly_payments: list[dict[str, Any]],
    extra_payments: list[dict[str, Any]],
    snapshot_total: float | None,
    snapshot_date: date | None,
    as_of: date,
) -> dict[str, Any]:
    """График — плановые суммы; после снимка банка списание в день перевода, не ждать 15-е."""
    state = _Balance(_decimal(principal_initial), rate_pct / 100, start_date, start_date)
    prior_plan = {row["paymentNo"]: prev for prev, row in zip(schedule, schedule[1:])}
    details: list[dict[str, Any]] = []
    events: list[tuple[date, int, Any]] = []
    matched_nos: set[int] = set()
    transferred = applied = extra_total = ZERO
    principal_estimated = False

    uses_snapshot = (
        snapshot_total is not None and snapshot_total >= 0
        and snapshot_date is not None and start_date <= snapshot_date <= as_of
    )
    apply_snapshot = snapshot_date if uses_snapshot else None

    for row in _monthly_transfers(schedule, monthly_payments, as_of):
        apply_date = _mortgage_apply_date(row, apply_snapshot)
        if apply_date < start_date:
            continue
        transferred += row.transferred
        pending = apply_date > as_of
        detail = {
            "txDate": row.transfer_date.isoformat(),
            "debitDate": apply_date.isoformat(),
            "isPending": pending,
            "transferred": float(row.transferred),
            "applied": 0.0,
            "surplus": 0.0,  # Остаток на счёте банка неизвестен.
            "earlyExtra": 0.0,
            "maxEarlyAllowed": float(_money(_decimal(row.plan["paymentTotal"]) * Decimal("0.2"))),
            "paymentNo": row.plan["paymentNo"],
            "dueDate": row.due_date.isoformat(),
            "interestApplied": 0.0,
            "principalApplied": 0.0,
            "balanceAfter": None,
            "scheduleBalanceAfter": row.plan["balanceAfter"],
            "paidEarly": False,
        }
        details.append(detail)
        if not pending and row.payable > 0:
            events.append((apply_date, 0, (row, detail)))
            if row.fully_funded:
                matched_nos.add(row.plan["paymentNo"])

    for item in extra_payments:
        if item.get("mode") == "snapshot":
            continue
        day, amount = _date(item.get("date")), _decimal(item.get("amount"))
        if day and start_date <= day <= as_of and amount > 0:
            events.append((day, 1, amount))

    if uses_snapshot:
        events.append((snapshot_date, 2, _decimal(snapshot_total)))

    # Снимок включает все списания на эту дату. Более ранние операции нужны
    # для разбивки тела/процентов и истории; после снимка повторно их не вычитаем.
    for day, kind, event in sorted(events, key=lambda row: (row[0], row[1])):
        state.accrue_to(day)
        if kind == 2:
            principal_estimated = state.reconcile(event)
            continue
        if kind == 1:
            principal_paid = min(state.principal, event)
            state.principal -= principal_paid
            extra_total += principal_paid
            continue

        row, detail = event
        interest = state.interest
        prev = prior_plan.get(row.plan["paymentNo"])
        planned_interest = _decimal(row.plan["interestPart"])
        if (
            prev and day == row.due_date and state.period_start == _date(prev["dueDate"])
            and state.principal == _decimal(prev["balanceAfter"])
            and abs(interest - planned_interest) <= CENT
        ):
            # При точном следовании графику брать проценты банка, в т.ч. на стыке лет.
            interest = planned_interest
        interest_paid, principal_paid = state.debit(row.payable, interest)
        applied += interest_paid + principal_paid
        detail.update(
            applied=float(interest_paid + principal_paid),
            interestApplied=float(interest_paid),
            principalApplied=float(principal_paid),
            balanceAfter=float(state.principal),
        )

    state.accrue_to(as_of)
    return {
        "principalRemaining": float(state.principal),
        "outstandingBalance": float(state.principal + state.interest),
        "accruedInterest": float(state.interest),
        "balanceAsOf": as_of.isoformat(),
        "principalEstimated": principal_estimated,
        "lastMatchedPaymentNo": max(matched_nos, default=0),
        "paymentsMatched": len(matched_nos),
        "surplusOnAccount": 0.0,
        "earlyPrincipalTotal": float(extra_total),
        "transferredTotal": float(transferred),
        "appliedTotal": float(applied),
        "paymentDetails": details,
        "extraPaymentsTotal": float(extra_total),
        "usedBalanceOverride": uses_snapshot,
        "balanceOverrideAsOf": snapshot_date.isoformat() if uses_snapshot else None,
    }
