"""State management for the PayTimeline Reflex UI."""

from __future__ import annotations

import copy
import csv
import io
import json
from datetime import date
from decimal import Decimal
from typing import Any

import reflex as rx

from paytimeline_ui.scenario import (
    BonusUI,
    AverageEarningsMonthUI,
    LeaveIntervalUI,
    MonthlySummaryUI,
    PayrollSettingsUI,
    SalaryPeriodUI,
    ScenarioUI,
    TimelineEventUI,
    default_scenario,
    event_to_ui,
    monthly_summary_to_ui,
    parse_date,
    scenario_to_input,
)
from payroll_core import calculate_timeline
from payroll_core.timeline import build_monthly_summary, build_warnings


class PayTimelineState(rx.State):
    """Global UI state for the PayTimeline application."""

    scenarios: dict[str, ScenarioUI] = {}
    current_scenario_id: str | None = None
    current_scenario: ScenarioUI = default_scenario()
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
        scenario = scenario_data or default_scenario().model_copy()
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
        if self.scenario_count <= 1:
            return
        if scenario_id in self.scenarios:
            del self.scenarios[scenario_id]
        if self.current_scenario_id == scenario_id:
            remaining = [scenario for scenario in self.scenario_list if scenario.id != scenario_id]
            self.current_scenario = remaining[0]
            self.current_scenario_id = self.current_scenario.id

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

    def update_average_month_field(self, month_key: str, field: str, value: str) -> None:
        """Update a field in an average earnings month entry."""
        for month in self.current_scenario.average_months:
            if month.month == month_key:
                if field == "excluded_calendar_days":
                    month.excluded_calendar_days = int(value) if value else 0
                    return
                setattr(month, field, value)
                return

    def update_average_month_month(self, month_key: str, new_month: str) -> None:
        """Update the month identifier for an average earnings entry."""
        for month in self.current_scenario.average_months:
            if month.month == month_key:
                month.month = new_month
                return

    def add_average_month(self) -> None:
        """Add a blank average earnings month entry."""
        self.current_scenario.average_months.append(
            AverageEarningsMonthUI(
                month="2024-01",
                included_amount="0.00",
                excluded_amount="0.00",
                excluded_calendar_days=0,
                fulltime_salary_at_that_moment="0.00",
            )
        )

    def remove_average_month(self, month_key: str) -> None:
        """Remove an average earnings month entry."""
        self.current_scenario.average_months = [
            month for month in self.current_scenario.average_months if month.month != month_key
        ]

    @rx.var
    def scenario_list(self) -> list[ScenarioUI]:
        """Return scenarios list including current if missing from the registry."""
        scenarios = list(self.scenarios.values())
        current_id = self.current_scenario.id
        if not any(scenario.id == current_id for scenario in scenarios):
            scenarios.append(self.current_scenario)
        return scenarios

    @rx.var
    def scenario_count(self) -> int:
        """Count scenarios including the current one if needed."""
        return len(self.scenario_list)

    def create_new_scenario(self) -> None:
        """Create a new scenario with a unique id."""
        existing_ids = {scenario.id for scenario in self.scenario_list}
        index = 1
        new_id = f"scenario-{index}"
        while new_id in existing_ids:
            index += 1
            new_id = f"scenario-{index}"
        self.create_scenario(new_id)

    def rename_scenario(self, scenario_id: str, name: str) -> None:
        """Rename a scenario by id."""
        scenario = self.scenarios.get(scenario_id)
        if scenario:
            scenario.name = name
        if self.current_scenario.id == scenario_id:
            self.current_scenario.name = name

    def duplicate_scenario_auto(self, source_id: str) -> None:
        """Duplicate a scenario using a new unique id."""
        existing_ids = {scenario.id for scenario in self.scenario_list}
        index = 1
        new_id = f"{source_id}-copy-{index}"
        while new_id in existing_ids:
            index += 1
            new_id = f"{source_id}-copy-{index}"
        self.duplicate_scenario(source_id, new_id)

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
            event_date = parse_date(event.date)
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

    def upload_scenario_json(self, file: Any) -> None:
        """Upload and parse a scenario JSON file."""
        try:
            payload = self._extract_upload_payload(file)
            data = json.loads(payload)
            self.load_scenario_from_json(data)
        except json.JSONDecodeError:
            self.error_message = "Не удалось прочитать JSON сценария."
        except ValueError as exc:
            self.error_message = str(exc)

    def _extract_upload_payload(self, file: Any) -> str:
        if isinstance(file, (list, tuple)):
            if not file:
                raise ValueError("Файл сценария не выбран.")
            return self._extract_upload_payload(file[0])
        if isinstance(file, bytes):
            return file.decode("utf-8")
        if isinstance(file, str):
            return file
        if hasattr(file, "read"):
            content = file.read()
            if isinstance(content, bytes):
                return content.decode("utf-8")
            if isinstance(content, str):
                return content
        raise ValueError("Неподдерживаемый формат файла сценария.")

    def load_scenario_from_json(self, data: dict[str, Any]) -> None:
        """Validate and load a scenario JSON payload."""
        try:
            scenario = ScenarioUI.model_validate(data)
        except Exception as exc:
            raise ValueError("Схема JSON сценария несовместима.") from exc
        self.scenarios[scenario.id] = scenario
        self.current_scenario = scenario
        self.current_scenario_id = scenario.id
        self.error_message = None

    def recalculate(self) -> None:
        """Validate the current scenario, run core calculations, and store results."""
        self.is_calculating = True
        try:
            scenario = self.current_scenario or default_scenario()
            if not scenario.salary_periods:
                raise ValueError("Не задан ни один период оклада.")
            start_date = parse_date(scenario.start_date)
            end_date = parse_date(scenario.end_date)
            if start_date > end_date:
                raise ValueError("Дата окончания раньше даты начала.")
            profile_start = parse_date(scenario.profile.employment_start)
            profile_end = (
                parse_date(scenario.profile.employment_end)
                if scenario.profile.employment_end
                else None
            )
            if profile_end and profile_start > profile_end:
                raise ValueError("Дата начала работы позже даты окончания.")

            input_data = scenario_to_input(scenario)
            events = calculate_timeline(input_data)
            monthly = build_monthly_summary(events, input_data)
            self.timeline_events = [event_to_ui(event) for event in events]
            self.monthly_summary = [monthly_summary_to_ui(item) for item in monthly]
            self.warnings = build_warnings(events, input_data)
            self.error_message = None
        except Exception as exc:
            self.error_message = str(exc)
        finally:
            self.is_calculating = False
