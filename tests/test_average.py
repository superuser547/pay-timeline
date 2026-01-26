from __future__ import annotations

from datetime import date

from payroll_core.average import calc_vacation_pay_for_leave, get_average_period_for_leave
from payroll_core.models import AverageEarningsMonth, LeaveInterval, SalaryPeriod
from payroll_core.utils import Money

def test_vacation_pay_positive(build_calendar) -> None:
    leave = LeaveInterval(
        id="leave-avg",
        kind="annual_paid",
        start_date=date(2024, 3, 4),
        end_date=date(2024, 3, 17),
    )
    period_months = get_average_period_for_leave(leave.start_date)
    average_months = [
        AverageEarningsMonth(
            month=ym,
            included_amount=Money("100000.00"),
            excluded_amount=Money("0.00"),
            excluded_calendar_days=0,
            fulltime_salary_at_that_moment=Money("100000.00"),
        )
        for ym in period_months
    ]
    salary_periods = [
        SalaryPeriod(
            start_month=period_months[0],
            base_salary_fulltime=Money("100000.00"),
            base_salary_type="gross",
        )
    ]
    calendar = build_calendar(date(2024, 3, 1), date(2024, 3, 31))

    segments = calc_vacation_pay_for_leave(
        leave=leave,
        calendar=calendar,
        average_months=average_months,
        salary_periods=salary_periods,
    )

    total_vacation = sum((seg.vacation_pay for seg in segments), Money("0.00"))
    assert total_vacation > Money("0.00")
