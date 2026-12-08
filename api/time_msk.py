"""«Сегодня» по Europe/Moscow (сервер может жить в UTC)."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

MSK = ZoneInfo("Europe/Moscow")


def today_msk() -> date:
    return datetime.now(MSK).date()
