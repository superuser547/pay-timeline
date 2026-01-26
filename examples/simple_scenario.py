from __future__ import annotations

from datetime import date

from payroll_core.average import get_average_period_for_leave
from payroll_core.models import (
    AverageEarningsMonth,
    Bonus,
    CalculationInput,
    EmployeeProfile,
    LeaveInterval,
    PayrollSettings,
    SalaryPeriod,
)
from payroll_core.timeline import build_monthly_summary, calculate_timeline
from payroll_core.utils import Money, YearMonth


def build_average_months(leave_start: date, monthly_salary: Money) -> list[AverageEarningsMonth]:
    period_months = get_average_period_for_leave(leave_start)
    return [
        AverageEarningsMonth(
            month=ym,
            included_amount=monthly_salary,
            excluded_amount=Money("0.00"),
            excluded_calendar_days=0,
            fulltime_salary_at_that_moment=monthly_salary,
        )
        for ym in period_months
    ]


def main() -> None:
    year = 2024
    monthly_salary = Money("120000.00")

    profile = EmployeeProfile(
        employment_start=date(year, 1, 1),
        region_code="RU",
        weekly_hours=40.0,
        workweek_days=[0, 1, 2, 3, 4],
        tax_mode="progressive_2025",
    )

    salary_periods = [
        SalaryPeriod(
            start_month=YearMonth(year=year, month=1),
            end_month=YearMonth(year=year, month=12),
            base_salary_fulltime=monthly_salary,
            base_salary_type="gross",
        )
    ]

    leave = LeaveInterval(
        id="leave-summer",
        kind="annual_paid",
        start_date=date(year, 7, 8),
        end_date=date(year, 7, 21),
    )

    bonus = Bonus(
        id="bonus-q2",
        kind="quarterly",
        period_start=YearMonth(year=year, month=4),
        period_end=YearMonth(year=year, month=6),
        amount=Money("60000.00"),
        payout_rule="with_final",
    )

    payroll_settings = PayrollSettings(
        advance_day=10,
        final_day=5,
        advance_percent=Money("0.40"),
        advance_mode="percent",
        payday_shift_mode="previous_workday",
    )

    input_data = CalculationInput(
        profile=profile,
        salary_periods=salary_periods,
        average_months=build_average_months(leave.start_date, monthly_salary),
        bonuses=[bonus],
        leaves=[leave],
        payroll_settings=payroll_settings,
        start_date=date(year, 1, 1),
        end_date=date(year, 12, 31),
    )

    events = calculate_timeline(input_data)
    print("First 10 timeline events:")
    for event in events[:10]:
        amount_net = event.meta.get("amount_net", event.amount_gross)
        components = ", ".join(event.components)
        print(
            f"{event.date.isoformat()} | gross={event.amount_gross} | "
            f"net={amount_net} | components=[{components}]"
        )

    print("\nMonthly summary:")
    summaries = build_monthly_summary(events, input_data)
    for summary in summaries:
        print(
            f"{summary.month} | gross={summary.income_gross} | net={summary.income_net} "
            f"| ndfl={summary.ndfl} | delta={summary.delta_vs_nominal}"
        )


if __name__ == "__main__":
    main()
