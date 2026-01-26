from __future__ import annotations

from datetime import date, timedelta

import pytest

from payroll_core.models import (
    AverageEarningsMonth,
    Bonus,
    CalculationInput,
    EmployeeProfile,
    LeaveInterval,
    PayrollSettings,
    SalaryPeriod,
)
from payroll_core.timeline import calculate_timeline
from payroll_core.utils import Money, YearMonth
from payroll_core.worktime import compute_month_work_stats

def _patch_calendar(
    monkeypatch: pytest.MonkeyPatch,
    build_calendar,
    start: date,
    end: date,
) -> None:
    def _build_calendar(_start: date, _end: date, _region_code: str = "RU"):
        return build_calendar(start, end)

    monkeypatch.setattr("payroll_core.timeline.build_calendar", _build_calendar)


def _average_months_for(start_date: date) -> list[AverageEarningsMonth]:
    months = []
    current = YearMonth(year=start_date.year, month=start_date.month)
    for _ in range(12):
        if current.month == 1:
            current = YearMonth(year=current.year - 1, month=12)
        else:
            current = YearMonth(year=current.year, month=current.month - 1)
        months.append(current)
    months = months[::-1]
    return [
        AverageEarningsMonth(
            month=ym,
            included_amount=Money("100000.00"),
            excluded_amount=Money("0.00"),
            excluded_calendar_days=0,
            fulltime_salary_at_that_moment=Money("100000.00"),
        )
        for ym in months
    ]


def test_simple_month_timeline_two_payments(
    monkeypatch: pytest.MonkeyPatch,
    build_calendar,
) -> None:
    start_date = date(2024, 1, 1)
    end_date = date(2024, 2, 10)
    _patch_calendar(monkeypatch, build_calendar, start_date, end_date)

    profile = EmployeeProfile(
        employment_start=start_date,
        weekly_hours=40.0,
        workweek_days=[0, 1, 2, 3, 4],
        tax_mode="none",
    )
    ym = YearMonth(year=2024, month=1)
    input_data = CalculationInput(
        profile=profile,
        salary_periods=[
            SalaryPeriod(
                start_month=ym,
                base_salary_fulltime=Money("100000.00"),
                base_salary_type="gross",
            )
        ],
        average_months=[],
        bonuses=[],
        leaves=[],
        payroll_settings=PayrollSettings(
            advance_day=10,
            final_day=5,
            advance_percent=Money("0.40"),
            advance_mode="percent",
            payday_shift_mode="none",
        ),
        start_date=start_date,
        end_date=end_date,
    )

    events = calculate_timeline(input_data)
    january_events = [event for event in events if event.month_related == ym]

    assert len(january_events) == 2
    amounts = sorted(event.amount_gross for event in january_events)
    assert abs(amounts[0] - Money("40000.00")) < Money("0.01")
    assert abs(amounts[1] - Money("60000.00")) < Money("0.01")


def test_vacation_event_and_hours_reduction(
    monkeypatch: pytest.MonkeyPatch,
    build_calendar,
) -> None:
    start_date = date(2024, 3, 1)
    end_date = date(2024, 4, 10)
    _patch_calendar(monkeypatch, build_calendar, start_date, end_date)

    profile = EmployeeProfile(
        employment_start=start_date,
        weekly_hours=40.0,
        workweek_days=[0, 1, 2, 3, 4],
        tax_mode="none",
    )
    leave = LeaveInterval(
        id="leave-2",
        kind="annual_paid",
        start_date=date(2024, 3, 11),
        end_date=date(2024, 3, 24),
    )
    ym = YearMonth(year=2024, month=3)
    input_data = CalculationInput(
        profile=profile,
        salary_periods=[
            SalaryPeriod(
                start_month=ym,
                base_salary_fulltime=Money("100000.00"),
                base_salary_type="gross",
            )
        ],
        average_months=_average_months_for(leave.start_date),
        bonuses=[],
        leaves=[leave],
        payroll_settings=PayrollSettings(
            advance_day=10,
            final_day=5,
            advance_percent=Money("0.40"),
            advance_mode="percent",
            payday_shift_mode="none",
        ),
        start_date=start_date,
        end_date=end_date,
    )

    events = calculate_timeline(input_data)
    vacation_events = [event for event in events if "vacation" in event.components]
    assert len(vacation_events) == 1
    vacation_event = vacation_events[0]
    assert vacation_event.amount_gross > Money("0.00")
    assert vacation_event.date == leave.start_date - timedelta(days=3)

    calendar = build_calendar(date(2024, 3, 1), date(2024, 3, 31))
    stats = compute_month_work_stats(
        profile=profile,
        calendar=calendar,
        leaves=[leave],
        ym=ym,
        salary_periods=input_data.salary_periods,
    )
    assert stats.worked_hours < stats.norm_hours


def test_bonus_with_final_added_to_final_payment(
    monkeypatch: pytest.MonkeyPatch,
    build_calendar,
) -> None:
    start_date = date(2024, 5, 1)
    end_date = date(2024, 6, 10)
    _patch_calendar(monkeypatch, build_calendar, start_date, end_date)

    profile = EmployeeProfile(
        employment_start=start_date,
        weekly_hours=40.0,
        workweek_days=[0, 1, 2, 3, 4],
        tax_mode="none",
    )
    ym = YearMonth(year=2024, month=5)
    bonus = Bonus(
        id="bonus-1",
        kind="monthly",
        period_start=ym,
        period_end=ym,
        amount=Money("20000.00"),
        payout_rule="with_final",
    )
    input_data = CalculationInput(
        profile=profile,
        salary_periods=[
            SalaryPeriod(
                start_month=ym,
                base_salary_fulltime=Money("100000.00"),
                base_salary_type="gross",
            )
        ],
        average_months=[],
        bonuses=[bonus],
        leaves=[],
        payroll_settings=PayrollSettings(
            advance_day=10,
            final_day=5,
            advance_percent=Money("0.40"),
            advance_mode="percent",
            payday_shift_mode="none",
        ),
        start_date=start_date,
        end_date=end_date,
    )

    events = calculate_timeline(input_data)
    may_events = [event for event in events if event.month_related == ym]
    final_event = next(event for event in may_events if "salary_final" in event.components)

    assert abs(final_event.amount_gross - Money("80000.00")) < Money("0.01")
    assert "bonus" in final_event.components
