from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from dash import Dash, Input, Output, State, dcc, html, no_update

from payroll_core.timeline import build_monthly_summary, calculate_timeline

from .schema import events_to_dataframe, summary_to_dataframe, ui_to_calculation_input
from .utils import format_money


def _empty_figure(title: str) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(title=title)
    return fig


def register_callbacks(app: Dash) -> None:
    @app.callback(
        Output("average-table", "data"),
        Input("add-average-row", "n_clicks"),
        State("average-table", "data"),
        prevent_initial_call=True,
    )
    def add_average_row(n_clicks: int, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        del n_clicks
        rows = rows or []
        rows.append(
            {
                "month": date.today().replace(day=1).isoformat(),
                "included_amount": 0,
                "excluded_calendar_days": 0,
                "fulltime_salary_at_that_moment": 0,
            }
        )
        return rows

    @app.callback(
        Output("leave-table", "data"),
        Input("add-leave-row", "n_clicks"),
        State("leave-table", "data"),
        prevent_initial_call=True,
    )
    def add_leave_row(n_clicks: int, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        del n_clicks
        rows = rows or []
        rows.append(
            {
                "kind": "annual_paid",
                "start_date": date.today().isoformat(),
                "end_date": date.today().isoformat(),
                "description": "",
            }
        )
        return rows

    @app.callback(
        Output("bonus-table", "data"),
        Input("add-bonus-row", "n_clicks"),
        State("bonus-table", "data"),
        prevent_initial_call=True,
    )
    def add_bonus_row(n_clicks: int, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        del n_clicks
        rows = rows or []
        rows.append(
            {
                "name": "",
                "period_start": date.today().replace(day=1).isoformat(),
                "period_end": date.today().replace(day=1).isoformat(),
                "amount": 0,
                "payout_rule": "with_final",
                "payout_date": "",
            }
        )
        return rows

    @app.callback(
        [
            Output("scenario-store", "data"),
            Output("events-store", "data"),
            Output("summary-store", "data"),
            Output("calculation-error", "children"),
            Output("summary-total-gross", "children"),
            Output("summary-total-net", "children"),
            Output("summary-total-ndfl", "children"),
            Output("summary-event-count", "children"),
        ],
        Input("calculate-button", "n_clicks"),
        State("timeline-start", "date"),
        State("timeline-end", "date"),
        State("employment-start", "date"),
        State("employment-end", "date"),
        State("region-code", "value"),
        State("workweek-days", "value"),
        State("weekly-hours", "value"),
        State("tax-mode", "value"),
        State("salary-start", "date"),
        State("salary-end", "date"),
        State("base-salary-fulltime", "value"),
        State("advance-mode", "value"),
        State("advance-share", "value"),
        State("advance-day", "value"),
        State("advance-cutoff-day", "value"),
        State("final-day", "value"),
        State("payday-shift-mode", "value"),
        State("average-table", "data"),
        State("leave-table", "data"),
        State("bonus-table", "data"),
        prevent_initial_call=False,
    )
    def calculate(
        n_clicks: int,
        timeline_start: str | None,
        timeline_end: str | None,
        employment_start: str | None,
        employment_end: str | None,
        region_code: str,
        workweek_days: list[int],
        weekly_hours: float,
        tax_mode: str,
        salary_start: str | None,
        salary_end: str | None,
        base_salary_fulltime: float,
        advance_mode: str,
        advance_share: float,
        advance_day: int,
        advance_cutoff_day: int,
        final_day: int,
        payday_shift_mode: str,
        average_table: list[dict[str, Any]],
        leave_table: list[dict[str, Any]],
        bonus_table: list[dict[str, Any]],
    ) -> tuple[Any, ...]:
        if not n_clicks:
            return (
                None,
                None,
                None,
                "",
                "",
                "",
                "",
                "",
            )

        ui_state = {
            "timeline_start": timeline_start,
            "timeline_end": timeline_end,
            "employment_start": employment_start,
            "employment_end": employment_end,
            "region_code": region_code,
            "workweek_days": workweek_days,
            "weekly_hours": weekly_hours,
            "tax_mode": tax_mode,
            "salary_start": salary_start,
            "salary_end": salary_end,
            "base_salary_fulltime": base_salary_fulltime,
            "advance_mode": advance_mode,
            "advance_share": advance_share,
            "advance_day": advance_day,
            "advance_cutoff_day": advance_cutoff_day,
            "final_day": final_day,
            "payday_shift_mode": payday_shift_mode,
            "average_table": average_table,
            "leave_table": leave_table,
            "bonus_table": bonus_table,
        }

        try:
            input_data = ui_to_calculation_input(ui_state)
            events = calculate_timeline(input_data)
            summary = build_monthly_summary(events, input_data)
            events_df = events_to_dataframe(events)
            summary_df = summary_to_dataframe(summary)

            total_gross = summary_df["income_gross"].sum() if not summary_df.empty else 0
            total_net = summary_df["income_net"].sum() if not summary_df.empty else 0
            total_ndfl = summary_df["ndfl"].sum() if not summary_df.empty else 0

            return (
                ui_state,
                events_df.to_dict("records"),
                summary_df.to_dict("records"),
                "",
                format_money(total_gross),
                format_money(total_net),
                format_money(total_ndfl),
                str(len(events)),
            )
        except ValueError as exc:
            return (
                no_update,
                no_update,
                no_update,
                html.Div(
                    [
                        html.P("Ошибка валидации данных:"),
                        html.Pre(str(exc)),
                    ]
                ),
                no_update,
                no_update,
                no_update,
                no_update,
            )
        except Exception:
            return (
                no_update,
                no_update,
                no_update,
                "Не удалось выполнить расчёт. Проверьте данные.",
                no_update,
                no_update,
                no_update,
                no_update,
            )

    @app.callback(
        [
            Output("timeline-table", "data"),
            Output("monthly-summary-table", "data"),
            Output("timeline-chart", "figure"),
            Output("monthly-chart", "figure"),
        ],
        Input("events-store", "data"),
        Input("summary-store", "data"),
        Input("event-type-filter", "value"),
    )
    def update_results(
        events_data: list[dict[str, Any]] | None,
        summary_data: list[dict[str, Any]] | None,
        event_filters: list[str],
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]], go.Figure, go.Figure]:
        if not events_data:
            return [], [], _empty_figure("События"), _empty_figure("Сводка")

        events_df = pd.DataFrame(events_data)
        summary_df = pd.DataFrame(summary_data or [])

        if event_filters:
            events_df = events_df[events_df["type"].isin(event_filters)]

        table_df = events_df.copy()
        if not table_df.empty:
            table_df["amount_gross"] = table_df["amount_gross"].apply(format_money)
            table_df["amount_net"] = table_df["amount_net"].apply(format_money)
            table_df["tax_withheld"] = table_df["tax_withheld"].apply(format_money)

        summary_table_df = summary_df.copy()
        if not summary_table_df.empty:
            summary_table_df["income_gross"] = summary_table_df["income_gross"].apply(
                format_money
            )
            summary_table_df["income_net"] = summary_table_df["income_net"].apply(
                format_money
            )
            summary_table_df["ndfl"] = summary_table_df["ndfl"].apply(format_money)
            summary_table_df["delta_vs_nominal"] = summary_table_df[
                "delta_vs_nominal"
            ].apply(format_money)

        if events_df.empty:
            timeline_fig = _empty_figure("События выплат")
        else:
            timeline_fig = px.bar(
                events_df,
                x="date",
                y="amount_net",
                color="type",
                title="Выплаты на руки по датам",
            )

        if summary_df.empty:
            monthly_fig = _empty_figure("Помесячная сводка")
        else:
            monthly_fig = px.bar(
                summary_df,
                x="month",
                y="income_net",
                title="Net по месяцам",
            )
            monthly_fig.add_scatter(
                x=summary_df["month"],
                y=summary_df["income_gross"],
                mode="lines+markers",
                name="Gross",
            )

        return (
            table_df.to_dict("records"),
            summary_table_df.to_dict("records"),
            timeline_fig,
            monthly_fig,
        )

    @app.callback(
        Output("download-timeline-data", "data"),
        Input("download-timeline", "n_clicks"),
        State("events-store", "data"),
        prevent_initial_call=True,
    )
    def download_timeline(n_clicks: int, events_data: list[dict[str, Any]] | None) -> Any:
        del n_clicks
        if not events_data:
            return no_update
        df = pd.DataFrame(events_data)
        return dcc.send_data_frame(df.to_csv, "timeline.csv", index=False)

    @app.callback(
        Output("download-summary-data", "data"),
        Input("download-summary", "n_clicks"),
        State("summary-store", "data"),
        prevent_initial_call=True,
    )
    def download_summary(n_clicks: int, summary_data: list[dict[str, Any]] | None) -> Any:
        del n_clicks
        if not summary_data:
            return no_update
        df = pd.DataFrame(summary_data)
        return dcc.send_data_frame(df.to_csv, "monthly_summary.csv", index=False)
