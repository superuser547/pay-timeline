from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from .utils import date_range


@dataclass(frozen=True)
class CalendarDay:
    date: date
    is_working: bool
    is_holiday: bool
    is_weekend: bool


def build_calendar(start: date, end: date, region_code: str = "RU") -> dict[date, CalendarDay]:
    """Build a minimal calendar map.

    Placeholder implementation: treats weekends as non-working, no holidays.
    """
    calendar: dict[date, CalendarDay] = {}
    for current in date_range(start, end):
        is_weekend = current.weekday() >= 5
        calendar[current] = CalendarDay(
            date=current,
            is_working=not is_weekend,
            is_holiday=False,
            is_weekend=is_weekend,
        )
    return calendar
