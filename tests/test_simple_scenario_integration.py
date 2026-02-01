from __future__ import annotations

from datetime import date

from paytimeline_dash.schema import get_default_average_months, ui_to_calculation_input
from payroll_core.timeline import build_monthly_summary, calculate_timeline
from payroll_core.utils import Money


def test_ui_pipeline_produces_timeline(monkeypatch) -> None:
    year = 2024
    monthly_salary = Money("120000.00")
    leave_start = date(year, 7, 8)
    average_months = get_default_average_months(leave_start, monthly_salary)

    ui_state = {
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
        "base_salary_fulltime": float(monthly_salary),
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

    monkeypatch.setattr("payroll_core.calendar.fetch_isdayoff_code", lambda *_: 0)
    input_data = ui_to_calculation_input(ui_state)
    events = calculate_timeline(input_data)
    summary = build_monthly_summary(events, input_data)

    assert events
    assert len(events) == 24
    assert summary
    assert sum(row.income_gross for row in summary) > 0
    assert sum(row.income_net for row in summary) > 0
