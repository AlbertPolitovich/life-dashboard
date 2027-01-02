"""Общие константы и агрегаты финансов."""

from __future__ import annotations

import calendar
from datetime import date
from decimal import Decimal
from statistics import median
from typing import TYPE_CHECKING, Any

from time_msk import today_msk

if TYPE_CHECKING:
    import psycopg

ASSETS_BASE_SOURCE_ORDER = ("darya_photo", "artem_salary", "artem_bonus")
FOOD_SLUGS = frozenset({"eda", "kafe"})
ASSETS_ACTUAL_SLUG = "assets_10"

# Порядок строк в CSV-выгрузке — как левая таблица Finance.xlsx
FINANCE_EXPORT_INCOME_SLUGS = (
    "darya_photo",
    "darya_salary",
    "artem_salary",
    "artem_bonus",
    "other",
)
FINANCE_EXPORT_CARRYOVER_SLUG = "carryover"
FINANCE_EXPORT_EXPENSE_SLUGS = (
    "assets_10",
    "kvartplata",
    "eda",
    "kafe",
    "proezd",
    "taksi",
    "svyaz",
    "internet",
    "avto",
    "krasota",
    "razvlecheniya",
    "sport",
    "nalogi",
    "biznes",
    "rebenok",
    "odezhda",
    "zdorovie",
    "dom_remont",
    "technika",
    "podarki",
    "otpusk",
    "obuchenie",
    "raznoe",
    "ipoteka",
    "nakopleniya_dasha",
)

GROUP_ORDER = (
    "Обязательные",
    "Питание",
    "Транспорт",
    "Дом",
    "Семья",
    "Здоровье/спорт",
    "Развитие",
    "Активы",
)


def parse_positive_amount(raw: Any) -> float | None:
    if raw is None:
        return None
    s = str(raw).strip().replace(",", ".").replace(" ", "")
    if not s:
        return None
    try:
        v = float(s)
    except ValueError:
        return None
    if v <= 0:
        return None
    return v


def num(v: Any) -> float:
    if v is None:
        return 0.0
    if isinstance(v, Decimal):
        return float(v)
    return float(v)


def round_money(v: float) -> float:
    return round(v, 2)


def month_bounds(year_month: str) -> tuple[date, date]:
    y, m = map(int, year_month.split("-"))
    last = calendar.monthrange(y, m)[1]
    return date(y, m, 1), date(y, m, last)


def month_last_day(year_month: str) -> date:
    return month_bounds(year_month)[1]


def year_bounds_through_month(year: int, through_month: int) -> tuple[date, date]:
    if through_month <= 0:
        # Пустой YTD (будущий год): граница без IllegalMonthError.
        return date(year, 1, 1), date(year, 1, 1)
    return date(year, 1, 1), date(year, through_month, calendar.monthrange(year, through_month)[1])


def shift_year_month(year: int, month: int, delta: int) -> tuple[int, int]:
    """Сдвиг месяца с переходом через год. month 1–12."""
    idx = year * 12 + (month - 1) + delta
    return idx // 12, idx % 12 + 1


def months_ending_at(year: int, month: int, count: int) -> list[str]:
    """Окно из `count` месяцев, заканчивающееся на year-month (включительно)."""
    if count <= 0 or month <= 0:
        return []
    out: list[str] = []
    for i in range(count - 1, -1, -1):
        y, m = shift_year_month(year, month, -i)
        out.append(f"{y:04d}-{m:02d}")
    return out


def month_keys_for_window(
    year: int,
    through_month: int,
    *,
    limit: int | None = None,
) -> list[str]:
    """Месяцы 1..through_month в году, либо последние `limit` с переходом через год."""
    if through_month <= 0:
        return []
    if limit is None:
        return [f"{year:04d}-{m:02d}" for m in range(1, through_month + 1)]
    within = [f"{year:04d}-{m:02d}" for m in range(1, through_month + 1)]
    if len(within) >= limit:
        return within[-limit:]
    need = limit - len(within)
    return months_ending_at(*shift_year_month(year, 1, -1), need) + within


def food_status(pct: float) -> str:
    if pct <= 25:
        return "ok"
    if pct <= 35:
        return "warn"
    return "bad"


def load_categories(conn: psycopg.Connection) -> list[dict[str, Any]]:
    return conn.execute(
        """
        SELECT id, slug, name, kind, group_name, color_key, is_fixed, is_system, sort_order
        FROM finance_categories
        ORDER BY sort_order, id
        """
    ).fetchall()


def category_by_slug(categories: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {str(c["slug"]): c for c in categories}


def category_by_id(categories: list[dict[str, Any]]) -> dict[int, dict[str, Any]]:
    return {int(c["id"]): c for c in categories}


def sum_by_category(
    conn: psycopg.Connection,
    date_from: date,
    date_to: date,
) -> dict[int, float]:
    rows = conn.execute(
        """
        SELECT category_id, COALESCE(SUM(amount), 0) AS total
        FROM finance_transactions
        WHERE tx_date >= %s AND tx_date <= %s
        GROUP BY category_id
        """,
        (date_from, date_to),
    ).fetchall()
    return {int(r["category_id"]): num(r["total"]) for r in rows}


def income_real_from_sums(
    sums: dict[int, float],
    by_id: dict[int, dict[str, Any]],
) -> float:
    total = 0.0
    for cid, amount in sums.items():
        cat = by_id.get(cid)
        if cat and cat["kind"] == "income":
            total += amount
    return total


def expenses_from_sums(
    sums: dict[int, float],
    by_id: dict[int, dict[str, Any]],
) -> float:
    total = 0.0
    for cid, amount in sums.items():
        cat = by_id.get(cid)
        if cat and cat["kind"] == "expense":
            total += amount
    return total


def slug_amount(sums: dict[int, float], by_id: dict[int, dict[str, Any]], slug: str) -> float:
    for cid, amount in sums.items():
        cat = by_id.get(cid)
        if cat and cat["slug"] == slug:
            return amount
    return 0.0


def compute_food_pct(income_real: float, food_amount: float) -> float:
    if income_real <= 0:
        return 0.0
    return round_money(food_amount / income_real * 100)


def compute_assets_metrics(
    sums: dict[int, float],
    by_id: dict[int, dict[str, Any]],
    by_slug: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    base = 0.0
    sources: list[dict[str, Any]] = []
    for slug in ASSETS_BASE_SOURCE_ORDER:
        cat = by_slug.get(slug)
        amount = sums.get(int(cat["id"]), 0.0) if cat else 0.0
        base += amount
        sources.append(
            {
                "slug": slug,
                "name": cat["name"] if cat else slug,
                "amount": round_money(amount),
            }
        )
    target = round_money(base * 0.10)
    actual_cat = by_slug.get(ASSETS_ACTUAL_SLUG)
    actual = sums.get(int(actual_cat["id"]), 0.0) if actual_cat else 0.0
    gap = round_money(target - actual)
    gap_pct = round_money(gap / target * 100) if target > 0 else 0.0
    return {
        "assetsBase": round_money(base),
        "assetsTarget": target,
        "assetsActual": round_money(actual),
        "assetsGap": gap,
        "assetsGapPct": gap_pct,
        "assetsBaseSources": sources,
    }


def build_income_payload(
    sums: dict[int, float],
    categories: list[dict[str, Any]],
    by_id: dict[int, dict[str, Any]],
) -> dict[str, Any]:
    income_real = income_real_from_sums(sums, by_id)
    carryover = round_money(slug_amount(sums, by_id, FINANCE_EXPORT_CARRYOVER_SLUG))
    return {
        "real": round_money(income_real),
        "carryover": carryover,
        "total": round_money(income_real + carryover),
        "sources": build_income_sources(sums, categories),
    }


def finance_min_year(conn: psycopg.Connection) -> int | None:
    row = conn.execute(
        "SELECT EXTRACT(YEAR FROM MIN(tx_date))::int AS y FROM finance_transactions"
    ).fetchone()
    if not row or row["y"] is None:
        return None
    return int(row["y"])


def explicit_year_carryover(
    conn: psycopg.Connection,
    year: int,
    categories: list[dict[str, Any]],
) -> float | None:
    """Сумма явных проводок «Остаток» за год; None — проводок нет."""
    cat = category_by_slug(categories).get(FINANCE_EXPORT_CARRYOVER_SLUG)
    if not cat:
        return None
    row = conn.execute(
        """
        SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS n
        FROM finance_transactions
        WHERE category_id = %s AND tx_date >= %s AND tx_date <= %s
        """,
        (int(cat["id"]), date(year, 1, 1), date(year, 12, 31)),
    ).fetchone()
    if not row or int(row["n"] or 0) == 0:
        return None
    return round_money(num(row["total"]))


def effective_year_carryover(
    conn: psycopg.Connection,
    year: int,
    categories: list[dict[str, Any]],
) -> float:
    """Остаток на январь: явная проводка или закрытие прошлого года (в т.ч. минус)."""
    explicit = explicit_year_carryover(conn, year, categories)
    if explicit is not None:
        return explicit
    min_year = finance_min_year(conn)
    if min_year is None or year <= min_year:
        return 0.0
    return compute_balance_ytd(conn, year - 1, 12, categories)


def apply_effective_carryover(
    income: dict[str, Any],
    carryover: float,
) -> dict[str, Any]:
    income["carryover"] = round_money(carryover)
    income["total"] = round_money(num(income.get("real")) + income["carryover"])
    return income


def ensure_carryover_chain(
    conn: psycopg.Connection,
    through_year: int,
    categories: list[dict[str, Any]],
) -> None:
    """Остаток читается из прошлого года; в схему без миграции минус/carryover_auto не пишем."""
    return


def build_income_sources(
    sums: dict[int, float],
    categories: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    sources: list[dict[str, Any]] = []
    for cat in categories:
        if cat["kind"] != "income":
            continue
        amount = sums.get(int(cat["id"]), 0.0)
        if amount <= 0:
            continue
        sources.append(
            {
                "categoryId": int(cat["id"]),
                "slug": cat["slug"],
                "name": cat["name"],
                "amount": round_money(amount),
            }
        )
    sources.sort(key=lambda x: (-x["amount"], x["name"]))
    return sources


def build_expense_groups(
    sums: dict[int, float],
    categories: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    grouped: dict[str, dict[str, Any]] = {}
    for cat in categories:
        if cat["kind"] != "expense":
            continue
        amount = sums.get(int(cat["id"]), 0.0)
        if amount <= 0:
            continue
        gname = cat["group_name"] or "Прочее"
        if gname not in grouped:
            grouped[gname] = {
                "group": gname,
                "colorKey": cat["color_key"],
                "total": 0.0,
                "categories": [],
            }
        grouped[gname]["total"] += amount
        grouped[gname]["categories"].append(
            {
                "categoryId": int(cat["id"]),
                "slug": cat["slug"],
                "name": cat["name"],
                "amount": round_money(amount),
            }
        )

    groups: list[dict[str, Any]] = []
    for gname in GROUP_ORDER:
        if gname not in grouped:
            continue
        g = grouped.pop(gname)
        g["total"] = round_money(g["total"])
        g["categories"].sort(key=lambda x: (-x["amount"], x["name"]))
        groups.append(g)
    for gname in sorted(grouped.keys()):
        g = grouped[gname]
        g["total"] = round_money(g["total"])
        g["categories"].sort(key=lambda x: (-x["amount"], x["name"]))
        groups.append(g)
    groups.sort(key=lambda x: -x["total"])
    return groups


def compute_balance_ytd(
    conn: psycopg.Connection,
    year: int,
    through_month: int,
    categories: list[dict[str, Any]],
) -> float:
    by_id = category_by_id(categories)
    d_from, d_to = year_bounds_through_month(year, through_month)
    sums = sum_by_category(conn, d_from, d_to)
    if through_month <= 0:
        carryover = 0.0
    else:
        explicit = explicit_year_carryover(conn, year, categories)
        if explicit is not None:
            carryover = explicit
        else:
            min_year = finance_min_year(conn)
            if min_year is None or year <= min_year:
                carryover = 0.0
            else:
                carryover = compute_balance_ytd(conn, year - 1, 12, categories)
    income_real = income_real_from_sums(sums, by_id)
    expenses = expenses_from_sums(sums, by_id)
    return round_money(carryover + income_real - expenses)


def monthly_income_real_series(
    conn: psycopg.Connection,
    year: int,
    through_month: int,
    categories: list[dict[str, Any]],
    *,
    limit: int | None = None,
    month_keys: list[str] | None = None,
) -> list[dict[str, Any]]:
    by_id = category_by_id(categories)
    keys = month_keys if month_keys is not None else month_keys_for_window(
        year, through_month, limit=limit
    )
    out: list[dict[str, Any]] = []
    for ym in keys:
        d_from, d_to = month_bounds(ym)
        sums = sum_by_category(conn, d_from, d_to)
        amount = income_real_from_sums(sums, by_id)
        out.append({"month": ym, "amount": round_money(amount)})
    return out


def monthly_balance_series(
    conn: psycopg.Connection,
    year: int,
    through_month: int,
    categories: list[dict[str, Any]],
    *,
    limit: int | None = None,
    month_keys: list[str] | None = None,
) -> list[dict[str, Any]]:
    by_id = category_by_id(categories)
    keys = month_keys if month_keys is not None else month_keys_for_window(
        year, through_month, limit=limit
    )
    out: list[dict[str, Any]] = []
    for ym in keys:
        d_from, d_to = month_bounds(ym)
        sums = sum_by_category(conn, d_from, d_to)
        income_real = income_real_from_sums(sums, by_id)
        expenses = expenses_from_sums(sums, by_id)
        out.append({"month": ym, "balance": round_money(income_real - expenses)})
    return out


def monthly_assets_series(
    conn: psycopg.Connection,
    year: int,
    through_month: int,
    categories: list[dict[str, Any]],
    *,
    limit: int | None = None,
    month_keys: list[str] | None = None,
) -> list[dict[str, Any]]:
    by_id = category_by_id(categories)
    by_slug = category_by_slug(categories)
    keys = month_keys if month_keys is not None else month_keys_for_window(
        year, through_month, limit=limit
    )
    out: list[dict[str, Any]] = []
    for ym in keys:
        d_from, d_to = month_bounds(ym)
        sums = sum_by_category(conn, d_from, d_to)
        assets = compute_assets_metrics(sums, by_id, by_slug)
        out.append(
            {
                "month": ym,
                "target": assets["assetsTarget"],
                "actual": assets["assetsActual"],
            }
        )
    return out


def ytd_through_month(
    year: int,
    through_month: int | None = None,
    *,
    today: date | None = None,
) -> int:
    """Сколько месяцев года включать в YTD (1–12); не дальше сегодняшнего месяца."""
    ref = today or today_msk()
    if through_month is None:
        if year < ref.year:
            return 12
        if year > ref.year:
            return 0
        return ref.month
    cap = max(1, min(12, through_month))
    if year > ref.year:
        return 0
    if year == ref.year:
        return min(cap, ref.month)
    return cap


def completed_months_through(
    year: int,
    through_month: int,
    *,
    today: date | None = None,
) -> int:
    """Сколько завершенных месяцев года можно брать в статистику дохода (без перехода через год)."""
    ref = today or today_msk()
    if through_month <= 0:
        return 0
    if year < ref.year:
        return through_month
    if year > ref.year:
        return 0
    # Для текущего года исключаем текущий (незавершенный) месяц.
    return max(0, min(through_month, ref.month - 1))


def completed_month_keys_rolling(
    year: int,
    through_month: int,
    *,
    limit: int = 12,
    today: date | None = None,
) -> list[str]:
    """Последние `limit` завершённых месяцев с переходом через границу года."""
    ref = today or today_msk()
    if limit <= 0:
        return []
    if year > ref.year:
        return []
    if year == ref.year:
        last_m = min(through_month, ref.month - 1)
        if last_m <= 0:
            return months_ending_at(year - 1, 12, limit)
        return months_ending_at(year, last_m, limit)
    return months_ending_at(year, through_month, min(limit, through_month))


def avg_monthly_assets_target(monthly: list[dict[str, Any]]) -> float:
    positive = [x["target"] for x in monthly if x["target"] > 0]
    if not positive:
        return 0.0
    return round_money(sum(positive) / len(positive))


def food_share_history(
    conn: psycopg.Connection,
    year: int,
    through_month: int,
    categories: list[dict[str, Any]],
    limit: int = 5,
    *,
    month_keys: list[str] | None = None,
) -> list[dict[str, Any]]:
    by_id = category_by_id(categories)
    by_slug = category_by_slug(categories)
    eda_id = int(by_slug["eda"]["id"]) if "eda" in by_slug else None
    kafe_id = int(by_slug["kafe"]["id"]) if "kafe" in by_slug else None
    keys = month_keys if month_keys is not None else month_keys_for_window(
        year, through_month, limit=limit
    )
    out: list[dict[str, Any]] = []
    for ym in keys:
        d_from, d_to = month_bounds(ym)
        sums = sum_by_category(conn, d_from, d_to)
        income_real = income_real_from_sums(sums, by_id)
        food_core = 0.0
        if eda_id:
            food_core += sums.get(eda_id, 0.0)
        food_cafe = 0.0
        if kafe_id:
            food_cafe += sums.get(kafe_id, 0.0)
        food_with_cafe = food_core + food_cafe
        pct_core = compute_food_pct(income_real, food_core)
        pct_cafe = compute_food_pct(income_real, food_cafe)
        pct_with_cafe = compute_food_pct(income_real, food_with_cafe)
        out.append(
            {
                "month": ym,
                "incomeReal": round_money(income_real),
                "foodCoreAmount": round_money(food_core),
                "foodCafeAmount": round_money(food_cafe),
                "pctCore": pct_core,
                "pctCafe": pct_cafe,
                "pctWithCafe": pct_with_cafe,
                "statusCore": food_status(pct_core),
                "statusCafe": food_status(pct_cafe),
                "statusWithCafe": food_status(pct_with_cafe),
            }
        )
    return out


def avg_median_income(monthly: list[dict[str, Any]]) -> tuple[float, float, int]:
    positive = [x["amount"] for x in monthly if x["amount"] > 0]
    if not positive:
        return 0.0, 0.0, 0
    return (
        round_money(sum(positive) / len(positive)),
        round_money(median(positive)),
        len(positive),
    )


def _as_date(raw: Any) -> date | None:
    if raw is None:
        return None
    if isinstance(raw, date):
        return raw
    try:
        return date.fromisoformat(str(raw)[:10])
    except ValueError:
        return None


def reminder_repeats_monthly(row: dict[str, Any]) -> bool:
    raw = row.get("repeat_monthly")
    if raw is None:
        return True
    return bool(raw)


def reminder_due_on(row: dict[str, Any], ref: date | None = None) -> date | None:
    """Ближайшее наступление: due_date если в будущем; иначе ежемесячно, если repeat_monthly."""
    ref = ref or today_msk()
    stored_due = _as_date(row.get("due_date"))
    if stored_due is not None and stored_due >= ref:
        return stored_due
    if not reminder_repeats_monthly(row):
        return None

    dom = int(row["day_of_month"])
    day_this_month = min(dom, calendar.monthrange(ref.year, ref.month)[1])
    candidate = date(ref.year, ref.month, day_this_month)
    if candidate >= ref:
        return candidate
    ny = ref.year + (1 if ref.month == 12 else 0)
    nm = 1 if ref.month == 12 else ref.month + 1
    day_next = min(dom, calendar.monthrange(ny, nm)[1])
    return date(ny, nm, day_next)


def reminder_to_api(row: dict[str, Any], ref: date | None = None) -> dict[str, Any]:
    ref = ref or today_msk()
    due = reminder_due_on(row, ref)
    stored_due = _as_date(row.get("due_date"))
    return {
        "id": int(row["id"]),
        "dayOfMonth": int(row["day_of_month"]),
        "dueDate": due.isoformat() if due else None,
        "storedDueDate": stored_due.isoformat() if stored_due else None,
        "repeatMonthly": reminder_repeats_monthly(row),
        "label": row["label"],
        "amountHint": round_money(num(row["amount_hint"])) if row["amount_hint"] is not None else None,
        "isActive": bool(row["is_active"]),
        "categoryId": int(row["category_id"]) if row["category_id"] else None,
        "categorySlug": row.get("category_slug"),
        "categoryName": row.get("category_name"),
    }


def upcoming_reminders(
    conn: psycopg.Connection,
    today: date | None = None,
    within_days: int = 3,
) -> list[dict[str, Any]]:
    ref = today or today_msk()
    rows = conn.execute(
        """
        SELECT r.id, r.day_of_month, r.due_date, r.repeat_monthly, r.label, r.amount_hint, r.is_active,
               r.category_id, c.slug AS category_slug, c.name AS category_name
        FROM finance_reminders r
        LEFT JOIN finance_categories c ON c.id = r.category_id
        WHERE r.is_active = true
        ORDER BY r.day_of_month, r.id
        """
    ).fetchall()
    result: list[dict[str, Any]] = []
    for row in rows:
        candidate = reminder_due_on(row, ref)
        if candidate is None:
            continue
        days_until = (candidate - ref).days
        if days_until > within_days:
            continue
        item = reminder_to_api(row, ref)
        item["daysUntil"] = days_until
        result.append(item)
    result.sort(key=lambda r: r["daysUntil"])
    return result


def next_reminder(
    conn: psycopg.Connection,
    today: date | None = None,
    within_days: int = 3,
) -> dict[str, Any] | None:
    items = upcoming_reminders(conn, today=today, within_days=within_days)
    return items[0] if items else None


def category_to_api(cat: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": int(cat["id"]),
        "slug": cat["slug"],
        "name": cat["name"],
        "kind": cat["kind"],
        "groupName": cat["group_name"],
        "colorKey": cat["color_key"],
        "isFixed": bool(cat["is_fixed"]),
        "isSystem": bool(cat["is_system"]),
        "sortOrder": int(cat["sort_order"]),
    }


def transaction_to_api(row: dict[str, Any], cat: dict[str, Any] | None) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": int(row["id"]),
        "txDate": row["tx_date"].isoformat(),
        "categoryId": int(row["category_id"]),
        "amount": round_money(num(row["amount"])),
        "source": row["source"],
        "createdAt": row["created_at"].isoformat() if row.get("created_at") else None,
    }
    if cat:
        out["categorySlug"] = cat["slug"]
        out["categoryName"] = cat["name"]
        out["kind"] = cat["kind"]
    if cat and cat["kind"] in ("income", "carryover") and row.get("income_note"):
        out["note"] = row["income_note"]
    return out
