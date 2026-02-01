from __future__ import annotations

from datetime import date

from dash import dcc, html
from dash.dash_table import DataTable


WEEKDAY_OPTIONS = [
    {"label": "Пн", "value": 0},
    {"label": "Вт", "value": 1},
    {"label": "Ср", "value": 2},
    {"label": "Чт", "value": 3},
    {"label": "Пт", "value": 4},
    {"label": "Сб", "value": 5},
    {"label": "Вс", "value": 6},
]


def _default_dates() -> tuple[date, date, date]:
    today = date.today()
    start = date(today.year, 1, 1)
    end = date(today.year, 12, 31)
    return today, start, end


def _section(title: str, children: list[html.Div | html.P | html.H3]) -> html.Div:
    return html.Div(
        [html.H3(title, className="section-title")] + children,
        className="section",
    )


def create_layout() -> html.Div:
    _, default_start, default_end = _default_dates()

    return html.Div(
        [
            dcc.Store(id="scenario-store"),
            dcc.Store(id="events-store"),
            dcc.Store(id="summary-store"),
            html.H1("PayTimeline — расчёт графика выплат"),
            html.Div(
                [
                    html.H4("Ограничения текущей версии"),
                    html.Ul(
                        [
                            html.Li("Ввод оклада только в формате gross (до НДФЛ)."),
                            html.Li(
                                "Поддерживаются только налоговые режимы "
                                "progressive_2025 и отключённый режим."
                            ),
                            html.Li(
                                "Больничные и неоплачиваемые отсутствия пока не "
                                "формируют отдельные выплаты."
                            ),
                        ]
                    ),
                ],
                className="notice",
            ),
            html.Div(
                [
                    html.Div(
                        [
                            html.Label("Период расчёта: начало"),
                            dcc.DatePickerSingle(
                                id="timeline-start",
                                date=default_start,
                            ),
                        ],
                        className="field",
                    ),
                    html.Div(
                        [
                            html.Label("Период расчёта: конец"),
                            dcc.DatePickerSingle(
                                id="timeline-end",
                                date=default_end,
                            ),
                        ],
                        className="field",
                    ),
                    html.Button("Рассчитать", id="calculate-button", n_clicks=0),
                ],
                className="header-controls",
            ),
            dcc.Loading(
                id="calculate-spinner",
                type="default",
                children=html.Div(id="calculation-error", className="error-box"),
            ),
            dcc.Tabs(
                [
                    dcc.Tab(
                        label="Dashboard",
                        children=[
                            _section(
                                "Краткий итог",
                                [
                                    html.Div(
                                        [
                                            html.Div(
                                                [
                                                    html.P("Всего начислено (gross)"),
                                                    html.H4(id="summary-total-gross"),
                                                ],
                                                className="summary-card",
                                            ),
                                            html.Div(
                                                [
                                                    html.P("Всего на руки (net)"),
                                                    html.H4(id="summary-total-net"),
                                                ],
                                                className="summary-card",
                                            ),
                                            html.Div(
                                                [
                                                    html.P("НДФЛ"),
                                                    html.H4(id="summary-total-ndfl"),
                                                ],
                                                className="summary-card",
                                            ),
                                            html.Div(
                                                [
                                                    html.P("Событий"),
                                                    html.H4(id="summary-event-count"),
                                                ],
                                                className="summary-card",
                                            ),
                                        ],
                                        className="summary-grid",
                                    ),
                                ],
                            ),
                            _section(
                                "Графики",
                                [
                                    dcc.Graph(id="timeline-chart"),
                                    dcc.Graph(id="monthly-chart"),
                                ],
                            ),
                        ],
                    ),
                    dcc.Tab(
                        label="Профиль и налоги",
                        children=[
                            _section(
                                "Профиль сотрудника",
                                [
                                    html.Div(
                                        [
                                            html.Label("Дата начала работы"),
                                            dcc.DatePickerSingle(
                                                id="employment-start",
                                                date=default_start,
                                            ),
                                        ],
                                        className="field",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Дата окончания работы (если есть)"),
                                            dcc.DatePickerSingle(
                                                id="employment-end",
                                                date=None,
                                            ),
                                        ],
                                        className="field",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Регион"),
                                            dcc.Input(
                                                id="region-code",
                                                value="RU",
                                                type="text",
                                            ),
                                        ],
                                        className="field",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Рабочие дни недели"),
                                            dcc.Checklist(
                                                id="workweek-days",
                                                options=WEEKDAY_OPTIONS,
                                                value=[0, 1, 2, 3, 4],
                                                inline=True,
                                            ),
                                        ],
                                        className="field",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Часы в неделю"),
                                            dcc.Input(
                                                id="weekly-hours",
                                                type="number",
                                                min=1,
                                                max=80,
                                                step=1,
                                                value=40,
                                            ),
                                        ],
                                        className="field",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Налоговый режим"),
                                            dcc.Dropdown(
                                                id="tax-mode",
                                                options=[
                                                    {
                                                        "label": "Прогрессивный НДФЛ 2025",
                                                        "value": "progressive_2025",
                                                    },
                                                    {
                                                        "label": "Налоги не считать",
                                                        "value": "none",
                                                    },
                                                ],
                                                value="progressive_2025",
                                                clearable=False,
                                            ),
                                        ],
                                        className="field",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Тип оклада"),
                                            dcc.Dropdown(
                                                id="base-salary-type",
                                                options=[
                                                    {
                                                        "label": "Оклад до НДФЛ (gross)",
                                                        "value": "gross",
                                                    }
                                                ],
                                                value="gross",
                                                clearable=False,
                                                disabled=True,
                                            ),
                                            html.P(
                                                "В текущей версии вводится только брутто-оклад.",
                                                className="hint",
                                            ),
                                        ],
                                        className="field",
                                    ),
                                ],
                            )
                        ],
                    ),
                    dcc.Tab(
                        label="Оклад и выплаты",
                        children=[
                            _section(
                                "Оклад",
                                [
                                    html.Div(
                                        [
                                            html.Label("Период оклада: старт месяца"),
                                            dcc.DatePickerSingle(
                                                id="salary-start",
                                                date=default_start,
                                            ),
                                        ],
                                        className="field",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Период оклада: конец месяца (опционально)"),
                                            dcc.DatePickerSingle(
                                                id="salary-end",
                                                date=None,
                                            ),
                                        ],
                                        className="field",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Оклад full-time, ₽"),
                                            dcc.Input(
                                                id="base-salary-fulltime",
                                                type="number",
                                                min=0,
                                                step=1000,
                                                value=120000,
                                            ),
                                        ],
                                        className="field",
                                    ),
                                ],
                            ),
                            _section(
                                "Настройки выплат",
                                [
                                    html.Div(
                                        [
                                            html.Label("Режим аванса"),
                                            dcc.Dropdown(
                                                id="advance-mode",
                                                options=[
                                                    {
                                                        "label": "Фиксированный процент",
                                                        "value": "percent",
                                                    },
                                                    {
                                                        "label": "Пропорционально отработанному времени",
                                                        "value": "proportional",
                                                    },
                                                ],
                                                value="percent",
                                                clearable=False,
                                            ),
                                        ],
                                        className="field",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Доля аванса (%)"),
                                            dcc.Input(
                                                id="advance-share",
                                                type="number",
                                                min=0,
                                                max=100,
                                                step=1,
                                                value=40,
                                            ),
                                            html.P(
                                                "Используется только при фиксированном проценте.",
                                                className="hint",
                                            ),
                                        ],
                                        className="field",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("День аванса"),
                                            dcc.Input(
                                                id="advance-day",
                                                type="number",
                                                min=1,
                                                max=31,
                                                step=1,
                                                value=10,
                                            ),
                                        ],
                                        className="field",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("День отсечки (для пропорционального аванса)"),
                                            dcc.Input(
                                                id="advance-cutoff-day",
                                                type="number",
                                                min=1,
                                                max=31,
                                                step=1,
                                                value=15,
                                            ),
                                        ],
                                        className="field",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("День окончательной выплаты"),
                                            dcc.Input(
                                                id="final-day",
                                                type="number",
                                                min=1,
                                                max=31,
                                                step=1,
                                                value=5,
                                            ),
                                        ],
                                        className="field",
                                    ),
                                    html.Div(
                                        [
                                            html.Label("Сдвиг выплаты"),
                                            dcc.Dropdown(
                                                id="payday-shift-mode",
                                                options=[
                                                    {
                                                        "label": "Не сдвигать",
                                                        "value": "none",
                                                    },
                                                    {
                                                        "label": "На предыдущий рабочий день",
                                                        "value": "previous_workday",
                                                    },
                                                    {
                                                        "label": "На следующий рабочий день",
                                                        "value": "next_workday",
                                                    },
                                                ],
                                                value="previous_workday",
                                                clearable=False,
                                            ),
                                        ],
                                        className="field",
                                    ),
                                ],
                            ),
                        ],
                    ),
                    dcc.Tab(
                        label="Средний заработок",
                        children=[
                            _section(
                                "Средний заработок (упрощённый ввод)",
                                [
                                    html.P(
                                        "Если таблица пустая, средний заработок рассчитывается по текущему "
                                        "окладу (full-time) согласно логике ядра.",
                                        className="hint",
                                    ),
                                    html.Button(
                                        "Добавить строку",
                                        id="add-average-row",
                                        n_clicks=0,
                                    ),
                                    DataTable(
                                        id="average-table",
                                        columns=[
                                            {
                                                "name": "Месяц (YYYY-MM-01)",
                                                "id": "month",
                                                "type": "text",
                                            },
                                            {
                                                "name": "Сумма для среднего, ₽",
                                                "id": "included_amount",
                                                "type": "numeric",
                                            },
                                            {
                                                "name": "Исключённые дни",
                                                "id": "excluded_calendar_days",
                                                "type": "numeric",
                                            },
                                            {
                                                "name": "Оклад full-time", 
                                                "id": "fulltime_salary_at_that_moment",
                                                "type": "numeric",
                                            },
                                        ],
                                        data=[],
                                        editable=True,
                                        row_deletable=True,
                                    ),
                                ],
                            )
                        ],
                    ),
                    dcc.Tab(
                        label="Отпуска",
                        children=[
                            _section(
                                "Отпуска",
                                [
                                    html.P(
                                        "Поддерживается только ежегодный оплачиваемый отпуск (annual_paid).",
                                        className="hint",
                                    ),
                                    html.Button(
                                        "Добавить отпуск",
                                        id="add-leave-row",
                                        n_clicks=0,
                                    ),
                                    DataTable(
                                        id="leave-table",
                                        columns=[
                                            {
                                                "name": "Тип",
                                                "id": "kind",
                                                "presentation": "dropdown",
                                            },
                                            {
                                                "name": "Дата начала",
                                                "id": "start_date",
                                                "type": "text",
                                            },
                                            {
                                                "name": "Дата окончания",
                                                "id": "end_date",
                                                "type": "text",
                                            },
                                            {
                                                "name": "Комментарий",
                                                "id": "description",
                                                "type": "text",
                                            },
                                        ],
                                        data=[],
                                        editable=True,
                                        row_deletable=True,
                                        dropdown={
                                            "kind": {
                                                "options": [
                                                    {
                                                        "label": "annual_paid",
                                                        "value": "annual_paid",
                                                    },
                                                    {
                                                        "label": "unpaid (не реализовано)",
                                                        "value": "unpaid",
                                                    },
                                                    {
                                                        "label": "sick (не реализовано)",
                                                        "value": "sick",
                                                    },
                                                    {
                                                        "label": "other (не реализовано)",
                                                        "value": "other",
                                                    },
                                                ]
                                            }
                                        },
                                    ),
                                ],
                            )
                        ],
                    ),
                    dcc.Tab(
                        label="Премии",
                        children=[
                            _section(
                                "Премии",
                                [
                                    html.P(
                                        "Поля include_in_average и distribution зарезервированы для будущих "
                                        "версий и пока не используются.",
                                        className="hint",
                                    ),
                                    html.Button(
                                        "Добавить премию",
                                        id="add-bonus-row",
                                        n_clicks=0,
                                    ),
                                    DataTable(
                                        id="bonus-table",
                                        columns=[
                                            {
                                                "name": "Название",
                                                "id": "name",
                                                "type": "text",
                                            },
                                            {
                                                "name": "Период с (YYYY-MM-01)",
                                                "id": "period_start",
                                                "type": "text",
                                            },
                                            {
                                                "name": "Период по (YYYY-MM-01)",
                                                "id": "period_end",
                                                "type": "text",
                                            },
                                            {
                                                "name": "Сумма, ₽",
                                                "id": "amount",
                                                "type": "numeric",
                                            },
                                            {
                                                "name": "Правило выплаты",
                                                "id": "payout_rule",
                                                "presentation": "dropdown",
                                            },
                                            {
                                                "name": "Дата выплаты (если fixed_date)",
                                                "id": "payout_date",
                                                "type": "text",
                                            },
                                        ],
                                        data=[],
                                        editable=True,
                                        row_deletable=True,
                                        dropdown={
                                            "payout_rule": {
                                                "options": [
                                                    {
                                                        "label": "with_final",
                                                        "value": "with_final",
                                                    },
                                                    {
                                                        "label": "fixed_date",
                                                        "value": "fixed_date",
                                                    },
                                                ]
                                            }
                                        },
                                    ),
                                ],
                            )
                        ],
                    ),
                    dcc.Tab(
                        label="Результаты",
                        children=[
                            _section(
                                "События выплат",
                                [
                                    dcc.Checklist(
                                        id="event-type-filter",
                                        options=[
                                            {
                                                "label": "Аванс",
                                                "value": "advance",
                                            },
                                            {
                                                "label": "Зарплата",
                                                "value": "salary",
                                            },
                                            {
                                                "label": "Отпускные",
                                                "value": "vacation",
                                            },
                                            {
                                                "label": "Премии",
                                                "value": "bonus",
                                            },
                                        ],
                                        value=["advance", "salary", "vacation", "bonus"],
                                        inline=True,
                                    ),
                                    html.Button(
                                        "Экспорт таймлайна в CSV",
                                        id="download-timeline",
                                        n_clicks=0,
                                    ),
                                    dcc.Download(id="download-timeline-data"),
                                    DataTable(
                                        id="timeline-table",
                                        columns=[
                                            {"name": "Дата", "id": "date"},
                                            {"name": "Тип", "id": "type"},
                                            {"name": "Gross", "id": "amount_gross"},
                                            {"name": "Net", "id": "amount_net"},
                                            {"name": "НДФЛ", "id": "tax_withheld"},
                                            {"name": "Компоненты", "id": "components"},
                                        ],
                                        data=[],
                                        page_size=12,
                                    ),
                                ],
                            ),
                            _section(
                                "Помесячная сводка",
                                [
                                    html.Button(
                                        "Экспорт сводки в CSV",
                                        id="download-summary",
                                        n_clicks=0,
                                    ),
                                    dcc.Download(id="download-summary-data"),
                                    DataTable(
                                        id="monthly-summary-table",
                                        columns=[
                                            {"name": "Месяц", "id": "month"},
                                            {"name": "Gross", "id": "income_gross"},
                                            {"name": "Net", "id": "income_net"},
                                            {"name": "НДФЛ", "id": "ndfl"},
                                            {
                                                "name": "Отклонение от оклада",
                                                "id": "delta_vs_nominal",
                                            },
                                        ],
                                        data=[],
                                        page_size=12,
                                    ),
                                ],
                            ),
                        ],
                    ),
                ]
            ),
        ],
        className="app-container",
    )
