"""State management for the PayTimeline Reflex UI."""

from __future__ import annotations

import copy
from typing import Any

import reflex as rx


class PayTimelineState(rx.State):
    """Global UI state for the PayTimeline application."""

    scenarios: dict[str, dict[str, Any]] = {}
    current_scenario_id: str | None = None
    timeline_events: list[dict[str, Any]] = []
    monthly_summary: list[dict[str, Any]] = []
    warnings: list[str] = []
    is_calculating: bool = False
    error_message: str | None = None
    active_page: str = "dashboard"

    def set_active_page(self, page: str) -> None:
        """Set the currently active page identifier."""
        self.active_page = page

    def select_scenario(self, scenario_id: str | None) -> None:
        """Switch the currently active scenario."""
        if scenario_id is None or scenario_id in self.scenarios:
            self.current_scenario_id = scenario_id

    def create_scenario(self, scenario_id: str, scenario_data: dict[str, Any] | None = None) -> None:
        """Create a new scenario and make it active."""
        self.scenarios[scenario_id] = scenario_data or {}
        self.current_scenario_id = scenario_id

    def duplicate_scenario(self, source_id: str, new_id: str) -> None:
        """Duplicate an existing scenario into a new one."""
        if source_id not in self.scenarios:
            return
        self.scenarios[new_id] = copy.deepcopy(self.scenarios[source_id])
        self.current_scenario_id = new_id

    def delete_scenario(self, scenario_id: str) -> None:
        """Delete a scenario by id and clear selection if needed."""
        if scenario_id in self.scenarios:
            del self.scenarios[scenario_id]
        if self.current_scenario_id == scenario_id:
            self.current_scenario_id = None
