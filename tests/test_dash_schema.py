from __future__ import annotations

from datetime import date

from paytimeline_dash.schema import get_default_average_months, ui_to_calculation_input
from payroll_core.utils import Money, YearMonth


def _build_ui_state() -> dict:
    year = 2024
    monthly_salary = 120000
    leave_start = date(year, 7, 8)
    average_months = get_default_average_months(leave_start, Money("120000.00"))

    return {
        "timeline_start": date(year, 1, 1).isoformat(),
        "timeline_end": date(year, 12, 31).isoformat(),
        "employment_start": date(year, 1, 1).isoformat(),
        "employment_end": None,
        "region_code": "RU",
        "workweek_days": [0, 1, 2, 3, 4],
        "weekly_hours": 40,
        "tax_mode": "progressive_2025",
        "salary_start": date(year, 1, 1).isoformat(),
        "salary_end": date(year, 12, 1).isoformat(),
        "base_salary_fulltime": monthly_salary,
        "advance_mode": "percent",
        "advance_share": 40,
        "advance_day": 10,
        "advance_cutoff_day": 15,
        "final_day": 5,
        "payday_shift_mode": "previous_workday",
        "average_table": [
            {
                "month": date(row.month.year, row.month.month, 1).isoformat(),
                "included_amount": float(row.included_amount),
                "excluded_calendar_days": row.excluded_calendar_days,
                "fulltime_salary_at_that_moment": float(row.fulltime_salary_at_that_moment),
            }
            for row in average_months
        ],
        "leave_table": [
            {
                "kind": "annual_paid",
                "start_date": leave_start.isoformat(),
                "end_date": date(year, 7, 21).isoformat(),
                "description": "",
            }
        ],
        "bonus_table": [
            {
                "name": "Квартальная",
                "period_start": date(year, 4, 1).isoformat(),
                "period_end": date(year, 6, 1).isoformat(),
                "amount": 60000,
                "payout_rule": "with_final",
                "payout_date": "",
            }
        ],
    }


def test_ui_to_calculation_input_builds_models() -> None:
    ui_state = _build_ui_state()

    input_data = ui_to_calculation_input(ui_state)

    assert input_data.profile.employment_start == date(2024, 1, 1)
    assert input_data.profile.weekly_hours == 40.0
    assert input_data.salary_periods[0].start_month == YearMonth(year=2024, month=1)
    assert len(input_data.average_months) == 12
    assert input_data.leaves[0].start_date == date(2024, 7, 8)
    assert input_data.bonuses[0].amount == Money("60000")
    assert input_data.payroll_settings.advance_day == 10
    assert input_data.start_date == date(2024, 1, 1)
    assert input_data.end_date == date(2024, 12, 31)
