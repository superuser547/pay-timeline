"""Scenario UI models and conversion helpers."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

from payroll_core import calculate_timeline
from payroll_core.models import (
    AverageEarningsMonth,
    Bonus,
    CalculationInput,
    EmployeeProfile,
    LeaveInterval,
    PayrollSettings,
    SalaryPeriod,
    TimelineEvent,
)
from payroll_core.ndfl import invert_net_to_gross_monthly
from payroll_core.timeline import build_monthly_summary, build_warnings
from payroll_core.utils import Money, YearMonth


def build_scenario_list(
    scenarios: dict[str, ScenarioUI],
    current_scenario: ScenarioUI,
) -> list[ScenarioUI]:
    scenario_list = list(scenarios.values())
    if not any(scenario.id == current_scenario.id for scenario in scenario_list):
        scenario_list.append(current_scenario)
    return scenario_list


def create_new_scenario(
    scenarios: dict[str, ScenarioUI],
    current_scenario: ScenarioUI,
) -> tuple[dict[str, ScenarioUI], ScenarioUI]:
    existing_ids = {scenario.id for scenario in build_scenario_list(scenarios, current_scenario)}
    index = 1
    new_id = f"scenario-{index}"
    while new_id in existing_ids:
        index += 1
        new_id = f"scenario-{index}"
    scenario = default_scenario().model_copy()
    scenario.id = new_id
    updated = {**scenarios, new_id: scenario}
    return updated, scenario


def rename_scenario(
    scenarios: dict[str, ScenarioUI],
    current_scenario: ScenarioUI,
    scenario_id: str,
    name: str,
) -> tuple[dict[str, ScenarioUI], ScenarioUI]:
    updated = scenarios.copy()
    if scenario_id in updated:
        updated_scenario = updated[scenario_id].model_copy()
        updated_scenario.name = name
        updated[scenario_id] = updated_scenario
    if current_scenario.id == scenario_id:
        current_scenario = current_scenario.model_copy()
        current_scenario.name = name
    return updated, current_scenario


def duplicate_scenario_auto(
    scenarios: dict[str, ScenarioUI],
    current_scenario: ScenarioUI,
    source_id: str,
) -> tuple[dict[str, ScenarioUI], ScenarioUI]:
    source = scenarios.get(source_id)
    if source is None and current_scenario.id == source_id:
        source = current_scenario
    if source is None:
        return scenarios, current_scenario
    existing_ids = {scenario.id for scenario in build_scenario_list(scenarios, current_scenario)}
    index = 1
    new_id = f"{source_id}-copy-{index}"
    while new_id in existing_ids:
        index += 1
        new_id = f"{source_id}-copy-{index}"
    duplicated = source.model_copy(deep=True)
    duplicated.id = new_id
    updated = {**scenarios, new_id: duplicated}
    return updated, duplicated


def delete_scenario(
    scenarios: dict[str, ScenarioUI],
    current_scenario: ScenarioUI,
    scenario_id: str,
) -> tuple[dict[str, ScenarioUI], ScenarioUI]:
    scenario_list = build_scenario_list(scenarios, current_scenario)
    if len(scenario_list) <= 1:
        return scenarios, current_scenario
    updated = {key: value for key, value in scenarios.items() if key != scenario_id}
    if current_scenario.id == scenario_id:
        remaining = [scenario for scenario in scenario_list if scenario.id != scenario_id]
        return updated, remaining[0]
    return updated, current_scenario


class EmployeeProfileUI(BaseModel):
    employment_start: str
    employment_end: str | None = None
    region_code: str = "RU"
    weekly_hours: float = 40.0
    workweek_days: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4])
    tax_mode: Literal["none", "progressive_2025"] = "progressive_2025"
    tax_rate: Decimal = Decimal("0.13")


class SalaryPeriodUI(BaseModel):
    start_month: str
    end_month: str | None = None
    base_salary_fulltime: str
    base_salary_type: Literal["gross", "net"] = "gross"


class AverageEarningsMonthUI(BaseModel):
    month: str
    included_amount: str
    excluded_amount: str = "0.00"
    excluded_calendar_days: int = 0
    fulltime_salary_at_that_moment: str


class BonusUI(BaseModel):
    id: str
    kind: Literal["monthly", "quarterly", "annual", "one_time"]
    period_start: str
    period_end: str
    amount: str
    include_in_average: bool = True
    distribution: Literal["whole_to_month", "spread_over_period"] = "whole_to_month"
    payout_rule: Literal["with_final", "fixed_date"] = "with_final"
    payout_date: str | None = None


class LeaveIntervalUI(BaseModel):
    id: str
    kind: Literal["annual_paid", "unpaid", "sick", "other"] = "annual_paid"
    start_date: str
    end_date: str


class PayrollSettingsUI(BaseModel):
    advance_day: int
    final_day: int
    advance_mode: Literal["percent", "proportional"] = "percent"
    advance_percent: str = "0.40"
    advance_cutoff_day: int = 15
    payday_shift_mode: Literal["none", "previous_workday", "next_workday"] = "previous_workday"


class ScenarioUI(BaseModel):
    id: str
    name: str
    description: str | None = None
    profile: EmployeeProfileUI
    salary_periods: list[SalaryPeriodUI]
    average_months: list[AverageEarningsMonthUI] = Field(default_factory=list)
    bonuses: list[BonusUI] = Field(default_factory=list)
    leaves: list[LeaveIntervalUI] = Field(default_factory=list)
    payroll_settings: PayrollSettingsUI
    start_date: str
    end_date: str


class TimelineEventUI(BaseModel):
    date: str
    amount_gross: Decimal
    amount_net: Decimal
    components: list[str]
    month_related: str | None
    tax_withheld: Decimal
    meta: dict[str, Any] = Field(default_factory=dict)


class MonthlySummaryUI(BaseModel):
    month: str
    income_gross: Decimal
    income_net: Decimal
    ndfl: Decimal
    base_salary_nominal: Decimal
    delta_vs_nominal: Decimal


def parse_date(value: str) -> date:
    return date.fromisoformat(value)


def _parse_year_month(value: str) -> YearMonth:
    year, month = value.split("-", maxsplit=1)
    return YearMonth(year=int(year), month=int(month))


def _to_money(value: str) -> Money:
    return Decimal(value)


def scenario_to_input(scenario: ScenarioUI) -> CalculationInput:
    profile = EmployeeProfile(
        employment_start=parse_date(scenario.profile.employment_start),
        employment_end=(
            parse_date(scenario.profile.employment_end)
            if scenario.profile.employment_end
            else None
        ),
        region_code=scenario.profile.region_code,
        weekly_hours=scenario.profile.weekly_hours,
        workweek_days=scenario.profile.workweek_days,
        tax_mode=scenario.profile.tax_mode,
        tax_rate=scenario.profile.tax_rate,
    )
    salary_periods = [
        SalaryPeriod(
            start_month=_parse_year_month(period.start_month),
            end_month=_parse_year_month(period.end_month) if period.end_month else None,
            base_salary_fulltime=(
                _to_money(period.base_salary_fulltime)
                if period.base_salary_type == "gross"
                else invert_net_to_gross_monthly(_to_money(period.base_salary_fulltime))
            ),
            base_salary_type="gross",
        )
        for period in scenario.salary_periods
    ]
    average_months = [
        AverageEarningsMonth(
            month=_parse_year_month(month.month),
            included_amount=_to_money(month.included_amount),
            excluded_amount=_to_money(month.excluded_amount),
            excluded_calendar_days=month.excluded_calendar_days,
            fulltime_salary_at_that_moment=_to_money(month.fulltime_salary_at_that_moment),
        )
        for month in scenario.average_months
    ]
    bonuses = [
        Bonus(
            id=bonus.id,
            kind=bonus.kind,
            period_start=_parse_year_month(bonus.period_start),
            period_end=_parse_year_month(bonus.period_end),
            amount=_to_money(bonus.amount),
            include_in_average=bonus.include_in_average,
            distribution=bonus.distribution,
            payout_rule=bonus.payout_rule,
            payout_date=parse_date(bonus.payout_date) if bonus.payout_date else None,
        )
        for bonus in scenario.bonuses
    ]
    leaves = [
        LeaveInterval(
            id=leave.id,
            kind=leave.kind,
            start_date=parse_date(leave.start_date),
            end_date=parse_date(leave.end_date),
        )
        for leave in scenario.leaves
    ]
    payroll_settings = PayrollSettings(
        advance_day=scenario.payroll_settings.advance_day,
        final_day=scenario.payroll_settings.final_day,
        advance_mode=scenario.payroll_settings.advance_mode,
        advance_percent=_to_money(scenario.payroll_settings.advance_percent),
        advance_cutoff_day=scenario.payroll_settings.advance_cutoff_day,
        payday_shift_mode=scenario.payroll_settings.payday_shift_mode,
    )

    return CalculationInput(
        profile=profile,
        salary_periods=salary_periods,
        average_months=average_months,
        bonuses=bonuses,
        leaves=leaves,
        payroll_settings=payroll_settings,
        start_date=parse_date(scenario.start_date),
        end_date=parse_date(scenario.end_date),
    )


def event_to_ui(event: TimelineEvent) -> TimelineEventUI:
    month_related = None
    if event.month_related:
        month_related = f"{event.month_related.year:04d}-{event.month_related.month:02d}"
    amount_net = event.meta.get("amount_net", event.amount_gross)
    tax_withheld = event.meta.get("tax_withheld", Money("0.00"))
    return TimelineEventUI(
        date=event.date.isoformat(),
        amount_gross=event.amount_gross,
        amount_net=amount_net,
        components=event.components,
        month_related=month_related,
        tax_withheld=tax_withheld,
        meta=dict(event.meta),
    )


def monthly_summary_to_ui(summary: Any) -> MonthlySummaryUI:
    return MonthlySummaryUI(
        month=summary.month,
        income_gross=summary.income_gross,
        income_net=summary.income_net,
        ndfl=summary.ndfl,
        base_salary_nominal=summary.base_salary_nominal,
        delta_vs_nominal=summary.delta_vs_nominal,
    )


def default_scenario() -> ScenarioUI:
    return ScenarioUI(
        id="sample",
        name="Базовый сценарий",
        description="Пример данных для проверки расчета.",
        profile=EmployeeProfileUI(
            employment_start="2024-01-01",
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
                base_salary_fulltime="120000.00",
                base_salary_type="gross",
            )
        ],
        average_months=[],
        bonuses=[
            BonusUI(
                id="bonus-1",
                kind="monthly",
                period_start="2024-03",
                period_end="2024-03",
                amount="0.00",
                include_in_average=True,
                distribution="whole_to_month",
                payout_rule="with_final",
                payout_date=None,
            )
        ],
        leaves=[
            LeaveIntervalUI(
                id="leave-1",
                kind="annual_paid",
                start_date="2024-06-10",
                end_date="2024-06-21",
            )
        ],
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


def recalculate_scenario(scenario: ScenarioUI) -> tuple[list[TimelineEventUI], list[MonthlySummaryUI], list[str]]:
    input_data = scenario_to_input(scenario)
    events = calculate_timeline(input_data)
    monthly = build_monthly_summary(events, input_data)
    return (
        [event_to_ui(event) for event in events],
        [monthly_summary_to_ui(item) for item in monthly],
        build_warnings(events, input_data),
    )
