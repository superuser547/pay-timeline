from __future__ import annotations

from datetime import date
from decimal import Decimal

from payroll_core.models import EmployeeProfile, LeaveInterval, SalaryPeriod
from payroll_core.utils import Money, YearMonth
from payroll_core.worktime import compute_month_work_stats


def test_month_stats_without_leaves_matches_salary(build_calendar) -> None:
    profile = EmployeeProfile(
        employment_start=date(2024, 1, 1),
        weekly_hours=40.0,
        workweek_days=[0, 1, 2, 3, 4],
        tax_mode="none",
    )
    ym = YearMonth(year=2024, month=1)
    calendar = build_calendar(date(2024, 1, 1), date(2024, 1, 31))
    salary_periods = [
        SalaryPeriod(
            start_month=ym,
            base_salary_fulltime=Money("100000.00"),
            base_salary_type="gross",
        )
    ]

    stats = compute_month_work_stats(profile, calendar, [], ym, salary_periods)

    assert stats.norm_hours == stats.worked_hours
    assert abs(stats.base_wage - Money("100000.00")) < Money("0.01")


def test_month_stats_reduce_hours_for_leave(build_calendar) -> None:
    profile = EmployeeProfile(
        employment_start=date(2024, 1, 1),
        weekly_hours=40.0,
        workweek_days=[0, 1, 2, 3, 4],
        tax_mode="none",
    )
    ym = YearMonth(year=2024, month=2)
    calendar = build_calendar(date(2024, 2, 1), date(2024, 2, 29))
    salary_periods = [
        SalaryPeriod(
            start_month=ym,
            base_salary_fulltime=Money("120000.00"),
            base_salary_type="gross",
        )
    ]
    leave = LeaveInterval(
        id="leave-1",
        kind="annual_paid",
        start_date=date(2024, 2, 5),
        end_date=date(2024, 2, 18),
    )

    stats = compute_month_work_stats(profile, calendar, [leave], ym, salary_periods)

    assert stats.worked_hours < stats.norm_hours
    assert stats.hourly_rate >= Decimal("0")
