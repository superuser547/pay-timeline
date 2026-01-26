from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from .models import (
    AverageEarningsMonth,
    CalendarDay,
    LeaveInterval,
    SalaryPeriod,
    VacationSegment,
)
from .utils import Money, YearMonth, date_range, days_in_calendar_month, month_end, year_month


def _ym_key(ym: YearMonth) -> tuple[int, int]:
    return (ym.year, ym.month)


def get_average_period_for_leave(start_date: date) -> list[YearMonth]:
    start_ym = year_month(start_date)
    months: list[YearMonth] = []
    current = start_ym
    for _ in range(12):
        if current.month == 1:
            current = YearMonth(year=current.year - 1, month=12)
        else:
            current = YearMonth(year=current.year, month=current.month - 1)
        months.append(current)
    return months[::-1]


def filter_average_months(
    average_months: list[AverageEarningsMonth],
    period_months: list[YearMonth],
) -> list[AverageEarningsMonth]:
    period_keys = {_ym_key(ym) for ym in period_months}
    return [m for m in average_months if _ym_key(m.month) in period_keys]


def get_fulltime_salary_on_date(
    salary_periods: list[SalaryPeriod],
    target_date: date,
) -> Money:
    target_key = _ym_key(year_month(target_date))
    current: SalaryPeriod | None = None
    for period in salary_periods:
        start_key = _ym_key(period.start_month)
        end_key = _ym_key(period.end_month) if period.end_month else None
        if target_key < start_key:
            continue
        if end_key is not None and target_key > end_key:
            continue
        if current is None or start_key >= _ym_key(current.start_month):
            current = period
    if current is None:
        return Money("0.00")
    return current.base_salary_fulltime


def prepare_average_earnings(
    average_months: list[AverageEarningsMonth],
    salary_periods: list[SalaryPeriod],
    current_fulltime_salary: Money,
) -> tuple[Money, float]:
    sum_avg = Money("0.00")
    total_days_equiv = 0.0

    for month_data in average_months:
        fulltime_at_that_moment = (
            month_data.fulltime_salary_at_that_moment or current_fulltime_salary
        )
        if fulltime_at_that_moment > 0:
            coef = current_fulltime_salary / fulltime_at_that_moment
        else:
            coef = Money("1.00")

        adjusted_amount = month_data.included_amount * coef
        sum_avg += adjusted_amount

        total_calendar_days = days_in_calendar_month(month_data.month)
        excluded_days = min(month_data.excluded_calendar_days, total_calendar_days)
        worked_cal_days = total_calendar_days - excluded_days

        if worked_cal_days == total_calendar_days:
            days_equiv = 29.3
        else:
            days_equiv = 29.3 / total_calendar_days * worked_cal_days

        total_days_equiv += days_equiv

    return sum_avg, total_days_equiv


def calc_average_daily_earnings(
    average_months: list[AverageEarningsMonth],
    salary_periods: list[SalaryPeriod],
    leave_start_date: date,
) -> Money:
    period_months = get_average_period_for_leave(leave_start_date)
    months_data = filter_average_months(average_months, period_months)

    current_fulltime_salary = get_fulltime_salary_on_date(
        salary_periods,
        leave_start_date,
    )

    sum_avg, days_in_per = prepare_average_earnings(
        months_data,
        salary_periods,
        current_fulltime_salary,
    )

    if days_in_per <= 0:
        return current_fulltime_salary / Decimal("29.3")

    return sum_avg / Decimal(str(days_in_per))


def split_leave_into_segments(
    leave: LeaveInterval,
    calendar: dict[date, CalendarDay],
) -> list[VacationSegment]:
    segments: list[VacationSegment] = []
    current = leave.start_date

    while current <= leave.end_date:
        ym = year_month(current)
        segment_end = min(month_end(ym), leave.end_date)

        dates = date_range(current, segment_end)
        calendar_days_total = len(dates)
        holidays_inside = sum(
            1 for day in dates if calendar.get(day) and calendar[day].is_holiday
        )
        payable_days = calendar_days_total - holidays_inside

        segments.append(
            VacationSegment(
                leave_id=leave.id,
                month=ym,
                calendar_days_total=calendar_days_total,
                holidays_inside=holidays_inside,
                payable_days=payable_days,
                vacation_pay=Money("0.00"),
            )
        )

        current = segment_end + timedelta(days=1)

    return segments


def calc_vacation_pay_for_leave(
    leave: LeaveInterval,
    calendar: dict[date, CalendarDay],
    average_months: list[AverageEarningsMonth],
    salary_periods: list[SalaryPeriod],
) -> list[VacationSegment]:
    segments = split_leave_into_segments(leave, calendar)
    sdz = calc_average_daily_earnings(average_months, salary_periods, leave.start_date)

    for seg in segments:
        seg.vacation_pay = sdz * seg.payable_days

    return segments


def calc_ndfl_backwards_from_net(net_amount: Money, tax_rate: Decimal) -> Money:
    """Simple inverse calculation for flat tax rate scenarios."""
    if tax_rate >= 1:
        return Money("0.00")
    return net_amount / (Decimal("1") - tax_rate)
