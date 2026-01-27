from __future__ import annotations

from paytimeline_ui.scenario import (
    ScenarioUI,
    build_scenario_list,
    create_new_scenario,
    default_scenario,
    delete_scenario,
    duplicate_scenario_auto,
    rename_scenario,
)


def test_scenario_crud_flow() -> None:
    scenarios: dict[str, ScenarioUI] = {}
    current = default_scenario()

    scenario_list = build_scenario_list(scenarios, current)
    assert len(scenario_list) == 1

    scenarios, current = create_new_scenario(scenarios, current)
    assert current.id in scenarios

    scenarios, current = rename_scenario(scenarios, current, current.id, "Новый сценарий")
    assert current.name == "Новый сценарий"

    scenarios, duplicated = duplicate_scenario_auto(scenarios, current, current.id)
    assert duplicated.id in scenarios
    assert duplicated.id != current.id

    scenarios, current = delete_scenario(scenarios, current, current.id)
    assert current.id in {scenario.id for scenario in build_scenario_list(scenarios, current)}


def test_delete_last_scenario_is_protected() -> None:
    scenarios: dict[str, ScenarioUI] = {}
    current = default_scenario()

    scenarios, current = delete_scenario(scenarios, current, current.id)
    assert current.id == default_scenario().id
