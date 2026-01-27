"""Payroll settings page."""

import reflex as rx

from paytimeline_ui.state import PayTimelineState


def page() -> rx.Component:
    settings = PayTimelineState.current_scenario.payroll_settings
    return rx.vstack(
        rx.heading("Настройки выплат"),
        rx.vstack(
            rx.text("Дата аванса"),
            rx.input(
                type_="number",
                value=str(settings.advance_day),
                on_change=lambda value: PayTimelineState.update_payroll_settings_field(
                    "advance_day", value
                ),
            ),
            rx.text("Дата окончательной выплаты"),
            rx.input(
                type_="number",
                value=str(settings.final_day),
                on_change=lambda value: PayTimelineState.update_payroll_settings_field(
                    "final_day", value
                ),
            ),
            rx.text("Сдвиг, если выплата на выходной/праздник"),
            rx.select(
                rx.option("Не сдвигать", value="none"),
                rx.option("На предыдущий рабочий день", value="previous_workday"),
                rx.option("На следующий рабочий день", value="next_workday"),
                value=settings.payday_shift_mode,
                on_change=lambda value: PayTimelineState.update_payroll_settings_field(
                    "payday_shift_mode", value
                ),
            ),
            rx.text("Стратегия аванса"),
            rx.select(
                rx.option("Фиксированный процент", value="percent"),
                rx.option("Пропорционально отработанным часам", value="proportional"),
                value=settings.advance_mode,
                on_change=lambda value: PayTimelineState.update_payroll_settings_field(
                    "advance_mode", value
                ),
            ),
            rx.text("Процент аванса"),
            rx.input(
                type_="number",
                value=settings.advance_percent,
                on_change=lambda value: PayTimelineState.update_payroll_settings_field(
                    "advance_percent", value
                ),
            ),
            rx.text("Cutoff день для пропорциональной стратегии"),
            rx.input(
                type_="number",
                value=str(settings.advance_cutoff_day),
                on_change=lambda value: PayTimelineState.update_payroll_settings_field(
                    "advance_cutoff_day", value
                ),
            ),
        ),
        rx.button("Сохранить и пересчитать", on_click=PayTimelineState.recalculate),
        spacing="4",
    )
