from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

import pytest

from payroll_core.models import CalendarDay


@pytest.fixture
def build_calendar():
    def _build(start: date, end: date) -> dict[date, CalendarDay]:
        calendar: dict[date, CalendarDay] = {}
        current = start
        while current <= end:
            is_weekend = current.weekday() >= 5
            calendar[current] = CalendarDay(
                date=current,
                is_working=not is_weekend,
                is_holiday=False,
                is_weekend=is_weekend,
            )
            current += timedelta(days=1)
        return calendar

    return _build
