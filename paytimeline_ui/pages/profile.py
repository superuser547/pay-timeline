"""Profile and tax settings page."""

import reflex as rx

from paytimeline_ui.state import PayTimelineState


def page() -> rx.Component:
    profile = PayTimelineState.current_scenario.profile
    return rx.vstack(
        rx.heading("Профиль и налоги"),
        rx.vstack(
            rx.text("Дата начала работы"),
            rx.input(
                type_="date",
                value=profile.employment_start,
                on_change=lambda value: PayTimelineState.update_profile_field(
                    "employment_start", value
                ),
            ),
            rx.text("Дата окончания (опционально)"),
            rx.input(
                type_="date",
                value=profile.employment_end or "",
                on_change=lambda value: PayTimelineState.update_profile_field(
                    "employment_end", value
                ),
            ),
            rx.text("Страна/регион"),
            rx.select(
                rx.option("RU", value="RU"),
                value=profile.region_code,
                on_change=lambda value: PayTimelineState.update_profile_field(
                    "region_code", value
                ),
            ),
            rx.text("Часы в неделю"),
            rx.input(
                type_="number",
                value=str(profile.weekly_hours),
                on_change=lambda value: PayTimelineState.update_profile_field(
                    "weekly_hours", value
                ),
            ),
            rx.text("График"),
            rx.select(
                rx.option("5/2 (пн–пт)", value="5_2"),
                value="5_2",
                on_change=PayTimelineState.set_workweek_schedule,
            ),
            rx.text("Режим налогообложения"),
            rx.select(
                rx.option("Не учитывать налоги (только брутто)", value="none"),
                rx.option("Резидент РФ — прогрессивный НДФЛ (2025+)", value="progressive_2025"),
                value=profile.tax_mode,
                on_change=lambda value: PayTimelineState.update_profile_field(
                    "tax_mode", value
                ),
            ),
        ),
        rx.button("Сохранить и пересчитать", on_click=PayTimelineState.recalculate),
        spacing="4",
    )
