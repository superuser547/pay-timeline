"""State management for the PayTimeline Reflex UI."""

from __future__ import annotations

import copy
import csv
import io
import json
from datetime import date
from decimal import Decimal
from typing import Any, Literal

import reflex as rx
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
from payroll_core.timeline import build_monthly_summary, build_warnings
from payroll_core.utils import Money, YearMonth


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


def _parse_date(value: str) -> date:
    return date.fromisoformat(value)


def _parse_year_month(value: str) -> YearMonth:
    year, month = value.split("-", maxsplit=1)
    return YearMonth(year=int(year), month=int(month))


def _to_money(value: str) -> Money:
    return Decimal(value)


def _scenario_to_input(scenario: ScenarioUI) -> CalculationInput:
    profile = EmployeeProfile(
        employment_start=_parse_date(scenario.profile.employment_start),
        employment_end=(
            _parse_date(scenario.profile.employment_end)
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
            base_salary_fulltime=_to_money(period.base_salary_fulltime),
            base_salary_type=period.base_salary_type,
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
            payout_date=_parse_date(bonus.payout_date) if bonus.payout_date else None,
        )
        for bonus in scenario.bonuses
    ]
    leaves = [
        LeaveInterval(
            id=leave.id,
            kind=leave.kind,
            start_date=_parse_date(leave.start_date),
            end_date=_parse_date(leave.end_date),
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
        start_date=_parse_date(scenario.start_date),
        end_date=_parse_date(scenario.end_date),
    )


def _event_to_ui(event: TimelineEvent) -> TimelineEventUI:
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


def _monthly_summary_to_ui(summary: Any) -> MonthlySummaryUI:
    return MonthlySummaryUI(
        month=summary.month,
        income_gross=summary.income_gross,
        income_net=summary.income_net,
        ndfl=summary.ndfl,
        base_salary_nominal=summary.base_salary_nominal,
        delta_vs_nominal=summary.delta_vs_nominal,
    )


def _default_scenario() -> ScenarioUI:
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


class PayTimelineState(rx.State):
    """Global UI state for the PayTimeline application."""

    scenarios: dict[str, ScenarioUI] = {}
    current_scenario_id: str | None = None
    current_scenario: ScenarioUI = _default_scenario()
    timeline_events: list[TimelineEventUI] = []
    monthly_summary: list[MonthlySummaryUI] = []
    warnings: list[str] = []
    is_calculating: bool = False
    error_message: str | None = None
    active_page: str = "dashboard"

    def set_active_page(self, page: str) -> None:
        """Set the currently active page identifier."""
        self.active_page = page

    def select_scenario(self, scenario_id: str | None) -> None:
        """Switch the currently active scenario."""
        if scenario_id is None:
            self.current_scenario_id = None
            return
        scenario = self.scenarios.get(scenario_id)
        if scenario:
            self.current_scenario_id = scenario_id
            self.current_scenario = scenario

    def create_scenario(self, scenario_id: str, scenario_data: ScenarioUI | None = None) -> None:
        """Create a new scenario and make it active."""
        scenario = scenario_data or _default_scenario().model_copy()
        scenario.id = scenario_id
        self.scenarios[scenario_id] = scenario
        self.current_scenario_id = scenario_id
        self.current_scenario = scenario

    def duplicate_scenario(self, source_id: str, new_id: str) -> None:
        """Duplicate an existing scenario into a new one."""
        if source_id not in self.scenarios:
            return
        self.scenarios[new_id] = copy.deepcopy(self.scenarios[source_id])
        self.scenarios[new_id].id = new_id
        self.current_scenario_id = new_id
        self.current_scenario = self.scenarios[new_id]

    def delete_scenario(self, scenario_id: str) -> None:
        """Delete a scenario by id and clear selection if needed."""
        if scenario_id in self.scenarios:
            del self.scenarios[scenario_id]
        if self.current_scenario_id == scenario_id:
            self.current_scenario_id = None
            self.current_scenario = _default_scenario()

    def update_profile_field(self, field: str, value: str) -> None:
        """Update a field in the current scenario profile."""
        profile = self.current_scenario.profile
        if field == "weekly_hours":
            profile.weekly_hours = float(value) if value else 0.0
            return
        if field == "employment_end":
            profile.employment_end = value or None
            return
        setattr(profile, field, value)

    def set_workweek_schedule(self, value: str) -> None:
        """Set a simple workweek schedule."""
        if value == "5_2":
            self.current_scenario.profile.workweek_days = [0, 1, 2, 3, 4]

    def update_payroll_settings_field(self, field: str, value: str) -> None:
        """Update payroll settings for the current scenario."""
        settings = self.current_scenario.payroll_settings
        if field in {"advance_day", "final_day", "advance_cutoff_day"}:
            setattr(settings, field, int(value) if value else 0)
            return
        setattr(settings, field, value)

    def update_salary_period_field(self, index: int, field: str, value: str) -> None:
        """Update a salary period field by index."""
        period = self.current_scenario.salary_periods[index]
        setattr(period, field, value)

    def add_salary_period(self) -> None:
        """Add a blank salary period to the scenario."""
        self.current_scenario.salary_periods.append(
            SalaryPeriodUI(
                start_month="2024-01",
                end_month=None,
                base_salary_fulltime="0.00",
                base_salary_type="gross",
            )
        )

    def update_leave_field(self, index: int, field: str, value: str) -> None:
        """Update a leave interval field by index."""
        leave = self.current_scenario.leaves[index]
        setattr(leave, field, value)

    def add_leave(self) -> None:
        """Add a blank leave interval."""
        self.current_scenario.leaves.append(
            LeaveIntervalUI(
                id=f"leave-{len(self.current_scenario.leaves) + 1}",
                kind="annual_paid",
                start_date="2024-01-01",
                end_date="2024-01-01",
            )
        )

    def update_bonus_field(self, index: int, field: str, value: str) -> None:
        """Update a bonus field by index."""
        bonus = self.current_scenario.bonuses[index]
        if field == "include_in_average":
            bonus.include_in_average = value == "true"
            return
        if field == "payout_date":
            bonus.payout_date = value or None
            return
        setattr(bonus, field, value)

    def add_bonus(self) -> None:
        """Add a blank bonus entry."""
        self.current_scenario.bonuses.append(
            BonusUI(
                id=f"bonus-{len(self.current_scenario.bonuses) + 1}",
                kind="monthly",
                period_start="2024-01",
                period_end="2024-01",
                amount="0.00",
                include_in_average=True,
                distribution="whole_to_month",
                payout_rule="with_final",
                payout_date=None,
            )
        )

    @rx.var
    def total_net_income(self) -> str:
        """Total net income for the current timeline."""
        total = sum((event.amount_net for event in self.timeline_events), Decimal("0.00"))
        return f"{total:.2f}"

    @rx.var
    def next_payment_summary(self) -> str:
        """Summary for the ближайшая выплата."""
        today = date.today()
        for event in self.timeline_events:
            event_date = _parse_date(event.date)
            if event_date >= today:
                return f"{event.date} — {event.amount_net:.2f}"
        return "—"

    def download_timeline_csv(self) -> rx.Component:
        """Generate and download a CSV with the timeline."""
        output = io.StringIO()
        writer = csv.DictWriter(
            output,
            fieldnames=["date", "amount_gross", "amount_net", "components"],
        )
        writer.writeheader()
        for event in self.timeline_events:
            writer.writerow(
                {
                    "date": event.date,
                    "amount_gross": f"{event.amount_gross:.2f}",
                    "amount_net": f"{event.amount_net:.2f}",
                    "components": ",".join(event.components),
                }
            )
        return rx.download(
            data=output.getvalue(),
            filename="timeline.csv",
        )

    def download_scenario_json(self) -> rx.Component:
        """Generate and download the current scenario JSON."""
        payload = json.dumps(
            self.current_scenario.model_dump(),
            ensure_ascii=False,
            indent=2,
        )
        return rx.download(
            data=payload,
            filename="scenario.json",
        )

    def recalculate(self) -> None:
        """Validate the current scenario, run core calculations, and store results."""
        self.is_calculating = True
        try:
            scenario = self.current_scenario or _default_scenario()
            if not scenario.salary_periods:
                raise ValueError("Не задан ни один период оклада.")
            start_date = _parse_date(scenario.start_date)
            end_date = _parse_date(scenario.end_date)
            if start_date > end_date:
                raise ValueError("Дата окончания раньше даты начала.")
            profile_start = _parse_date(scenario.profile.employment_start)
            profile_end = (
                _parse_date(scenario.profile.employment_end)
                if scenario.profile.employment_end
                else None
            )
            if profile_end and profile_start > profile_end:
                raise ValueError("Дата начала работы позже даты окончания.")

            input_data = _scenario_to_input(scenario)
            events = calculate_timeline(input_data)
            monthly = build_monthly_summary(events, input_data)
            self.timeline_events = [_event_to_ui(event) for event in events]
            self.monthly_summary = [_monthly_summary_to_ui(item) for item in monthly]
            self.warnings = build_warnings(events, input_data)
            self.error_message = None
        except Exception as exc:
            self.error_message = str(exc)
        finally:
            self.is_calculating = False
