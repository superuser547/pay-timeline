"""Leaves management page."""

import reflex as rx

from paytimeline_ui.state import PayTimelineState


def page() -> rx.Component:
    leave = PayTimelineState.current_scenario.leaves[0]
    return rx.vstack(
        rx.heading("Отпуска"),
        rx.vstack(
            rx.text("Тип отпуска"),
            rx.select(
                rx.option("Ежегодный оплачиваемый", value="annual_paid"),
                rx.option("Неоплачиваемый", value="unpaid"),
                rx.option("Больничный", value="sick"),
                value=leave.kind,
                on_change=lambda value: PayTimelineState.update_leave_field(
                    0, "kind", value
                ),
            ),
            rx.text("Дата начала"),
            rx.input(
                type_="date",
                value=leave.start_date,
                on_change=lambda value: PayTimelineState.update_leave_field(
                    0, "start_date", value
                ),
            ),
            rx.text("Дата окончания"),
            rx.input(
                type_="date",
                value=leave.end_date,
                on_change=lambda value: PayTimelineState.update_leave_field(
                    0, "end_date", value
                ),
            ),
            rx.button("Добавить отпуск", on_click=PayTimelineState.add_leave),
        ),
        rx.button("Сохранить и пересчитать", on_click=PayTimelineState.recalculate),
        spacing="4",
    )
