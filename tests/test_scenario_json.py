from __future__ import annotations

import json

from payroll_core import calculate_timeline
from payroll_core.utils import Money
from paytimeline_ui.scenario import ScenarioUI, default_scenario, scenario_to_input


def test_scenario_json_roundtrip_preserves_timeline(build_calendar, monkeypatch) -> None:
    scenario = default_scenario()
    payload = json.dumps(scenario.model_dump(mode="json"), ensure_ascii=False)
    loaded = ScenarioUI.model_validate(json.loads(payload))

    input_original = scenario_to_input(scenario)
    input_loaded = scenario_to_input(loaded)

    calendar = build_calendar(input_original.start_date, input_original.end_date)
    monkeypatch.setattr("payroll_core.timeline.build_calendar", lambda *_: calendar)

    events_original = calculate_timeline(input_original)
    events_loaded = calculate_timeline(input_loaded)

    def _event_signature(event):
        return (
            event.date,
            event.amount_gross,
            event.meta.get("amount_net", Money("0.00")),
            event.meta.get("tax_withheld", Money("0.00")),
            tuple(event.components),
        )

    assert [_event_signature(event) for event in events_original] == [
        _event_signature(event) for event in events_loaded
    ]
