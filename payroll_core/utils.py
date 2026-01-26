from __future__ import annotations

from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

Money = Decimal


@dataclass(frozen=True)
class YearMonth:
    year: int
    month: int

    def __post_init__(self) -> None:
        if not 1 <= self.month <= 12:
            raise ValueError("month must be in 1..12")


def year_month(value: date) -> YearMonth:
    return YearMonth(year=value.year, month=value.month)


def all_dates_of_month(ym: YearMonth) -> list[date]:
    total_days = days_in_calendar_month(ym)
    return [date(ym.year, ym.month, day) for day in range(1, total_days + 1)]


def last_12_months_before(ym: YearMonth) -> list[YearMonth]:
    months: list[YearMonth] = []
    current = ym
    for _ in range(12):
        current = previous_month(current)
        months.append(current)
    return months[::-1]


def next_month(ym: YearMonth) -> YearMonth:
    if ym.month == 12:
        return YearMonth(year=ym.year + 1, month=1)
    return YearMonth(year=ym.year, month=ym.month + 1)


def previous_month(ym: YearMonth) -> YearMonth:
    if ym.month == 1:
        return YearMonth(year=ym.year - 1, month=12)
    return YearMonth(year=ym.year, month=ym.month - 1)


def days_in_calendar_month(ym: YearMonth) -> int:
    return monthrange(ym.year, ym.month)[1]


def month_start(ym: YearMonth) -> date:
    return date(ym.year, ym.month, 1)


def month_end(ym: YearMonth) -> date:
    total_days = days_in_calendar_month(ym)
    return date(ym.year, ym.month, total_days)


def date_range(start: date, end: date) -> list[date]:
    if end < start:
        return []
    current = start
    result: list[date] = []
    while current <= end:
        result.append(current)
        current += timedelta(days=1)
    return result
