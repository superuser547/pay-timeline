"""Export page for PayTimeline UI."""

import reflex as rx

from paytimeline_ui.state import PayTimelineState


def page() -> rx.Component:
    return rx.vstack(
        rx.heading("Экспорт / Импорт"),
        rx.button(
            "Скачать CSV таймлайна",
            on_click=PayTimelineState.download_timeline_csv,
        ),
        rx.button(
            "Скачать JSON сценария",
            on_click=PayTimelineState.download_scenario_json,
        ),
        rx.upload(
            rx.button("Импортировать сценарий из JSON"),
            accept={"application/json": [".json"]},
            multiple=False,
            on_drop=PayTimelineState.upload_scenario_json,
        ),
        spacing="4",
    )
