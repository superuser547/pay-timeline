from __future__ import annotations

from datetime import date
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

try:  # pragma: no cover - optional dependency
    from isdayoff import isdayoff as isdayoff_client
except Exception:  # pragma: no cover - optional dependency
    isdayoff_client = None

from .models import CalendarDay
from .utils import date_range


class CalendarServiceError(RuntimeError):
    """Ошибка доступа к календарному сервису для статуса рабочих дней."""


_DAY_CODE_CACHE: dict[tuple[date, str], int] = {}


def fetch_isdayoff_code_http(day: date, region_code: str) -> int:
    """Запросить статус дня через HTTP API isDayOff."""
    params = urlencode({"date": day.strftime("%Y%m%d"), "cc": region_code.lower()})
    url = f"https://isdayoff.ru/api/getdata?{params}"
    request = Request(url, method="GET")
    try:
        with urlopen(request, timeout=10) as response:
            payload = response.read().decode("utf-8").strip()
    except (HTTPError, URLError, TimeoutError) as exc:
        raise CalendarServiceError("Failed to fetch calendar data from isDayOff API.") from exc
    if not payload or not payload[0].isdigit():
        raise CalendarServiceError("Invalid response from isDayOff API.")
    return int(payload[0])


def fetch_isdayoff_code(day: date, region_code: str) -> int:
    """Вернуть код isDayOff, используя библиотеку isdayoff или HTTP."""
    if isdayoff_client is not None:
        try:
            result = isdayoff_client(day, country=region_code)
        except Exception as exc:  # pragma: no cover - depends on external service
            raise CalendarServiceError("Failed to fetch calendar data via isdayoff library.") from exc
        try:
            return int(str(result).strip()[0])
        except (ValueError, IndexError) as exc:
            raise CalendarServiceError("Invalid response from isdayoff library.") from exc
    return fetch_isdayoff_code_http(day, region_code)


def _get_day_code(day: date, region_code: str, fetcher: Callable[[date, str], int]) -> int:
    key = (day, region_code)
    if key in _DAY_CODE_CACHE:
        return _DAY_CODE_CACHE[key]
    code = fetcher(day, region_code)
    _DAY_CODE_CACHE[key] = code
    return code


def build_calendar(start: date, end: date, region_code: str = "RU") -> dict[date, CalendarDay]:
    """Построить календарь рабочих/нерабочих дней для диапазона дат."""
    calendar: dict[date, CalendarDay] = {}
    for current in date_range(start, end):
        day_code = _get_day_code(current, region_code, fetch_isdayoff_code)
        is_weekend = current.weekday() >= 5
        is_holiday = day_code == 2
        calendar[current] = CalendarDay(
            date=current,
            is_working=(day_code == 0) and not is_weekend,
            is_holiday=is_holiday,
            is_weekend=is_weekend,
        )
    return calendar
