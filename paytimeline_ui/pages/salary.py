"""Salary history page."""

import reflex as rx

from paytimeline_ui.state import PayTimelineState


def page() -> rx.Component:
    period = PayTimelineState.current_scenario.salary_periods[0]
    return rx.vstack(
        rx.heading("Оклад и история доходов"),
        rx.vstack(
            rx.text("Тип ввода"),
            rx.select(
                rx.option("До налога (gross)", value="gross"),
                rx.option("На руки (net)", value="net"),
                value=period.base_salary_type,
                on_change=lambda value: PayTimelineState.update_salary_period_field(
                    0, "base_salary_type", value
                ),
            ),
            rx.text("Размер оклада при полной занятости"),
            rx.input(
                type_="number",
                value=period.base_salary_fulltime,
                on_change=lambda value: PayTimelineState.update_salary_period_field(
                    0, "base_salary_fulltime", value
                ),
            ),
            rx.text("С (месяц/год)"),
            rx.input(
                type_="month",
                value=period.start_month,
                on_change=lambda value: PayTimelineState.update_salary_period_field(
                    0, "start_month", value
                ),
            ),
            rx.text("По (месяц/год, опционально)"),
            rx.input(
                type_="month",
                value=period.end_month or "",
                on_change=lambda value: PayTimelineState.update_salary_period_field(
                    0, "end_month", value
                ),
            ),
            rx.button("Добавить период с другим окладом", on_click=PayTimelineState.add_salary_period),
        ),
        rx.button("Сохранить и пересчитать", on_click=PayTimelineState.recalculate),
        spacing="4",
    )
