"""Average earnings history page."""

import reflex as rx

from paytimeline_ui.state import PayTimelineState


def _average_row(month: rx.Var) -> rx.Component:
    return rx.tr(
        rx.td(
            rx.input(
                type_="month",
                value=month.month,
                on_change=lambda value: PayTimelineState.update_average_month_month(
                    month.month, value
                ),
            )
        ),
        rx.td(
            rx.input(
                type_="number",
                value=month.included_amount,
                on_change=lambda value: PayTimelineState.update_average_month_field(
                    month.month, "included_amount", value
                ),
            )
        ),
        rx.td(
            rx.input(
                type_="number",
                value=month.excluded_amount,
                on_change=lambda value: PayTimelineState.update_average_month_field(
                    month.month, "excluded_amount", value
                ),
            )
        ),
        rx.td(
            rx.input(
                type_="number",
                value=str(month.excluded_calendar_days),
                on_change=lambda value: PayTimelineState.update_average_month_field(
                    month.month, "excluded_calendar_days", value
                ),
            )
        ),
        rx.td(
            rx.input(
                type_="number",
                value=month.fulltime_salary_at_that_moment,
                on_change=lambda value: PayTimelineState.update_average_month_field(
                    month.month, "fulltime_salary_at_that_moment", value
                ),
            )
        ),
        rx.td(
            rx.button(
                "Удалить",
                on_click=lambda: PayTimelineState.remove_average_month(month.month),
            )
        ),
    )


def page() -> rx.Component:
    return rx.vstack(
        rx.heading("История начислений для среднего заработка"),
        rx.text(
            "Введите реальные суммы начислений, которые учитываются при расчёте среднего "
            "заработка для отпускных. Эти данные помогают точнее рассчитать отпускные выплаты."
        ),
        rx.text(
            "Если данных нет, можно оставить список пустым — расчет будет опираться на оклады."
        ),
        rx.table(
            rx.thead(
                rx.tr(
                    rx.th("Месяц"),
                    rx.th("Включённая сумма"),
                    rx.th("Исключённая сумма"),
                    rx.th("Исключаемые дни"),
                    rx.th("Оклад на тот момент"),
                    rx.th("Действия"),
                )
            ),
            rx.tbody(
                rx.foreach(PayTimelineState.current_scenario.average_months, _average_row),
            ),
        ),
        rx.button("Добавить месяц", on_click=PayTimelineState.add_average_month),
        rx.button("Сохранить и пересчитать", on_click=PayTimelineState.recalculate),
        spacing="4",
    )
