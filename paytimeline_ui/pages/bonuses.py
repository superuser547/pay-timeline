"""Bonuses management page."""

import reflex as rx

from paytimeline_ui.state import PayTimelineState


def page() -> rx.Component:
    bonus = PayTimelineState.current_scenario.bonuses[0]
    return rx.vstack(
        rx.heading("Премии и разовые выплаты"),
        rx.vstack(
            rx.text("Тип премии"),
            rx.select(
                rx.option("Ежемесячная", value="monthly"),
                rx.option("Квартальная", value="quarterly"),
                rx.option("Годовая", value="annual"),
                rx.option("Разовая", value="one_time"),
                value=bonus.kind,
                on_change=lambda value: PayTimelineState.update_bonus_field(0, "kind", value),
            ),
            rx.text("Период начала (месяц/год)"),
            rx.input(
                type_="month",
                value=bonus.period_start,
                on_change=lambda value: PayTimelineState.update_bonus_field(
                    0, "period_start", value
                ),
            ),
            rx.text("Период окончания (месяц/год)"),
            rx.input(
                type_="month",
                value=bonus.period_end,
                on_change=lambda value: PayTimelineState.update_bonus_field(
                    0, "period_end", value
                ),
            ),
            rx.text("Сумма"),
            rx.input(
                type_="number",
                value=bonus.amount,
                on_change=lambda value: PayTimelineState.update_bonus_field(
                    0, "amount", value
                ),
            ),
            rx.text("Входит в средний заработок"),
            rx.select(
                rx.option("Да", value="true"),
                rx.option("Нет", value="false"),
                value="true" if bonus.include_in_average else "false",
                on_change=lambda value: PayTimelineState.update_bonus_field(
                    0, "include_in_average", value
                ),
            ),
            rx.text("Способ учёта в среднем"),
            rx.select(
                rx.option("Целиком в месяц начисления", value="whole_to_month"),
                rx.option("Равномерно по периоду", value="spread_over_period"),
                value=bonus.distribution,
                on_change=lambda value: PayTimelineState.update_bonus_field(
                    0, "distribution", value
                ),
            ),
            rx.text("Способ выплаты"),
            rx.select(
                rx.option("Вместе с окончательной зарплатой за период", value="with_final"),
                rx.option("В конкретную дату", value="fixed_date"),
                value=bonus.payout_rule,
                on_change=lambda value: PayTimelineState.update_bonus_field(
                    0, "payout_rule", value
                ),
            ),
            rx.text("Дата выплаты (если задано)"),
            rx.input(
                type_="date",
                value=bonus.payout_date or "",
                on_change=lambda value: PayTimelineState.update_bonus_field(
                    0, "payout_date", value
                ),
            ),
            rx.button("Добавить премию", on_click=PayTimelineState.add_bonus),
        ),
        rx.button("Сохранить и пересчитать", on_click=PayTimelineState.recalculate),
        spacing="4",
    )
