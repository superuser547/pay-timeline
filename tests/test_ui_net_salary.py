from __future__ import annotations

from decimal import Decimal

from payroll_core import calculate_timeline
from payroll_core.ndfl import invert_net_to_gross_monthly
from payroll_core.utils import Money
from paytimeline_ui.scenario import (
    EmployeeProfileUI,
    PayrollSettingsUI,
    SalaryPeriodUI,
    ScenarioUI,
    scenario_to_input,
)


def _base_scenario(base_salary_type: str, base_salary_fulltime: str) -> ScenarioUI:
    return ScenarioUI(
        id="scenario",
        name="Scenario",
        description=None,
        profile=EmployeeProfileUI(
            employment_start="2024-01-01",
            employment_end=None,
            region_code="RU",
            weekly_hours=40.0,
            workweek_days=[0, 1, 2, 3, 4],
            tax_mode="progressive_2025",
            tax_rate=Decimal("0.13"),
        ),
        salary_periods=[
            SalaryPeriodUI(
                start_month="2024-01",
                end_month=None,
                base_salary_fulltime=base_salary_fulltime,
                base_salary_type=base_salary_type,
            )
        ],
        average_months=[],
        bonuses=[],
        leaves=[],
        payroll_settings=PayrollSettingsUI(
            advance_day=25,
            final_day=10,
            advance_mode="percent",
            advance_percent="0.40",
            advance_cutoff_day=15,
            payday_shift_mode="previous_workday",
        ),
        start_date="2024-01-01",
        end_date="2024-12-31",
    )


def test_net_salary_conversion_matches_gross_tax(build_calendar, monkeypatch) -> None:
    net_month = Money("100000.00")
    gross_month = invert_net_to_gross_monthly(net_month)

    scenario_net = _base_scenario("net", f"{net_month:.2f}")
    scenario_gross = _base_scenario("gross", f"{gross_month:.2f}")

    input_net = scenario_to_input(scenario_net)
    input_gross = scenario_to_input(scenario_gross)

    calendar = build_calendar(input_net.start_date, input_net.end_date)
    monkeypatch.setattr("payroll_core.timeline.build_calendar", lambda *_: calendar)

    events_net = calculate_timeline(input_net)
    events_gross = calculate_timeline(input_gross)

    tax_net = sum((event.meta["tax_withheld"] for event in events_net), Money("0.00"))
    tax_gross = sum((event.meta["tax_withheld"] for event in events_gross), Money("0.00"))

    assert abs(tax_net - tax_gross) <= Money("0.01")
