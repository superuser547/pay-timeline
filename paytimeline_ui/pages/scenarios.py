"""Scenarios management page."""

import reflex as rx

from paytimeline_ui.state import PayTimelineState


def _scenario_card(scenario: rx.Var) -> rx.Component:
    return rx.box(
        rx.vstack(
            rx.input(
                value=scenario.name,
                on_change=lambda value: PayTimelineState.rename_scenario(
                    scenario.id, value
                ),
            ),
            rx.text(f"ID: {scenario.id}"),
            rx.hstack(
                rx.button(
                    "Открыть",
                    on_click=lambda: PayTimelineState.select_scenario(scenario.id),
                ),
                rx.button(
                    "Копировать",
                    on_click=lambda: PayTimelineState.duplicate_scenario_auto(
                        scenario.id
                    ),
                ),
                rx.button(
                    "Удалить",
                    on_click=lambda: PayTimelineState.delete_scenario(scenario.id),
                    disabled=PayTimelineState.scenario_count <= 1,
                ),
            ),
        ),
    )


def page() -> rx.Component:
    return rx.vstack(
        rx.heading("Сценарии"),
        rx.button("Создать сценарий", on_click=PayTimelineState.create_new_scenario),
        rx.vstack(
            rx.foreach(PayTimelineState.scenario_list, _scenario_card),
        ),
        spacing="4",
    )
