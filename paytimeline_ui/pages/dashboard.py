"""Dashboard page for PayTimeline UI."""

import reflex as rx

from paytimeline_ui.state import PayTimelineState


def _event_row(event: rx.Var) -> rx.Component:
    return rx.tr(
        rx.td(event.date),
        rx.td(event.amount_gross),
        rx.td(event.amount_net),
        rx.td(event.components),
    )


def _summary_row(summary: rx.Var) -> rx.Component:
    return rx.tr(
        rx.td(summary.month),
        rx.td(summary.income_gross),
        rx.td(summary.income_net),
        rx.td(summary.ndfl),
        rx.td(summary.delta_vs_nominal),
    )


def page() -> rx.Component:
    return rx.vstack(
        rx.heading("Dashboard"),
        rx.cond(
            PayTimelineState.error_message,
            rx.alert(
                rx.alert_icon(),
                rx.alert_title("Ошибка"),
                rx.alert_description(PayTimelineState.error_message),
                status="error",
            ),
        ),
        rx.cond(
            PayTimelineState.warnings,
            rx.alert(
                rx.alert_icon(),
                rx.alert_title("Предупреждения"),
                rx.alert_description(
                    rx.vstack(
                        rx.foreach(PayTimelineState.warnings, lambda item: rx.text(item)),
                        align_items="flex-start",
                    ),
                ),
                status="warning",
            ),
        ),
        rx.hstack(
            rx.vstack(
                rx.text("Суммарный доход net"),
                rx.text(PayTimelineState.total_net_income),
            ),
            rx.vstack(
                rx.text("Ближайшая выплата"),
                rx.text(PayTimelineState.next_payment_summary),
            ),
        ),
        rx.heading("Таймлайн выплат"),
        rx.table(
            rx.thead(
                rx.tr(
                    rx.th("Дата"),
                    rx.th("Gross"),
                    rx.th("Net"),
                    rx.th("Компоненты"),
                )
            ),
            rx.tbody(
                rx.foreach(PayTimelineState.timeline_events, _event_row),
            ),
        ),
        rx.heading("Помесячная сводка"),
        rx.table(
            rx.thead(
                rx.tr(
                    rx.th("Месяц"),
                    rx.th("Gross"),
                    rx.th("Net"),
                    rx.th("НДФЛ"),
                    rx.th("Δ vs номинал"),
                )
            ),
            rx.tbody(
                rx.foreach(PayTimelineState.monthly_summary, _summary_row),
            ),
        ),
        spacing="4",
    )
