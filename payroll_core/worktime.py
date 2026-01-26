from __future__ import annotations

from datetime import date
from decimal import Decimal

from .models import CalendarDay, EmployeeProfile, LeaveInterval, MonthWorkStats, SalaryPeriod
from .utils import Money, YearMonth, all_dates_of_month, date_range


def get_fte(profile: EmployeeProfile) -> Decimal:
    return Decimal(str(profile.weekly_hours)) / Decimal("40")


def _ym_key(ym: YearMonth) -> tuple[int, int]:
    return (ym.year, ym.month)


def get_base_salary_fulltime_for_month(
    ym: YearMonth,
    salary_periods: list[SalaryPeriod] | None = None,
) -> Money:
    periods = salary_periods or []
    target = _ym_key(ym)
    current: SalaryPeriod | None = None

    for period in periods:
        start_key = _ym_key(period.start_month)
        end_key = _ym_key(period.end_month) if period.end_month else None
        if target < start_key:
            continue
        if end_key is not None and target > end_key:
            continue
        if current is None or start_key >= _ym_key(current.start_month):
            current = period

    if current is None:
        return Money("0.00")
    return current.base_salary_fulltime


def build_leave_index(leaves: list[LeaveInterval]) -> dict[date, list[LeaveInterval]]:
    index: dict[date, list[LeaveInterval]] = {}
    for leave in leaves:
        for leave_day in date_range(leave.start_date, leave.end_date):
            index.setdefault(leave_day, []).append(leave)
    return index


def is_date_blocked_by_leave(
    target_date: date,
    index: dict[date, list[LeaveInterval]],
) -> bool:
    return bool(index.get(target_date))


def compute_month_work_stats(
    profile: EmployeeProfile,
    calendar: dict[date, CalendarDay],
    leaves: list[LeaveInterval],
    ym: YearMonth,
    salary_periods: list[SalaryPeriod] | None = None,
) -> MonthWorkStats:
    days_in_month = all_dates_of_month(ym)
    workweek_days = profile.workweek_days
    hours_per_day = (
        profile.weekly_hours / len(workweek_days) if workweek_days else 0.0
    )
    fte = get_fte(profile)

    leaves_by_date = build_leave_index(leaves)

    norm_hours = 0.0
    worked_hours = 0.0

    for current_date in days_in_month:
        cal_info = calendar.get(current_date)
        if cal_info is None:
            continue
        if cal_info.is_working and current_date.weekday() in workweek_days:
            norm_hours += hours_per_day
            if not is_date_blocked_by_leave(current_date, leaves_by_date):
                worked_hours += hours_per_day

    base_salary_fulltime = get_base_salary_fulltime_for_month(ym, salary_periods)
    salary_nominal = base_salary_fulltime * fte

    if norm_hours > 0:
        norm_hours_decimal = Decimal(str(norm_hours))
        hourly_rate = salary_nominal / norm_hours_decimal
    else:
        hourly_rate = Money("0.00")

    worked_hours_decimal = Decimal(str(worked_hours))
    base_wage = hourly_rate * worked_hours_decimal

    return MonthWorkStats(
        month=ym,
        norm_hours=norm_hours,
        worked_hours=worked_hours,
        hourly_rate=hourly_rate,
        base_wage=base_wage,
    )
