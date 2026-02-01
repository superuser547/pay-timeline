from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

from pydantic import ValidationError

from payroll_core.average import get_average_period_for_leave
from payroll_core.models import (
    AverageEarningsMonth,
    Bonus,
    CalculationInput,
    EmployeeProfile,
    LeaveInterval,
    PayrollSettings,
    SalaryPeriod,
    TimelineEvent,
)
from payroll_core.timeline import MonthlySummary
from payroll_core.utils import Money, YearMonth


def _parse_date(value: Any, field: str, errors: list[str]) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            errors.append(f"{field}: некорректная дата '{value}'")
            return None
    errors.append(f"{field}: некорректный формат даты")
    return None


def _parse_year_month(value: Any, field: str, errors: list[str]) -> YearMonth | None:
    parsed = _parse_date(value, field, errors)
    if parsed is None:
        return None
    return YearMonth(year=parsed.year, month=parsed.month)


def _parse_decimal(value: Any, field: str, errors: list[str]) -> Decimal | None:
    if value in (None, ""):
        return None
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        errors.append(f"{field}: некорректное число '{value}'")
        return None


def _parse_int(value: Any, field: str, errors: list[str]) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (ValueError, TypeError):
        errors.append(f"{field}: некорректное целое число '{value}'")
        return None


def ui_to_calculation_input(ui_state: dict[str, Any]) -> CalculationInput:
    errors: list[str] = []

    employment_start = _parse_date(ui_state.get("employment_start"), "Дата начала работы", errors)
    employment_end = _parse_date(ui_state.get("employment_end"), "Дата окончания работы", errors)
    region_code = (ui_state.get("region_code") or "RU").strip() or "RU"
    workweek_days = ui_state.get("workweek_days") or [0, 1, 2, 3, 4]
    weekly_hours = _parse_decimal(ui_state.get("weekly_hours"), "Часы в неделю", errors)
    tax_mode = ui_state.get("tax_mode") or "progressive_2025"

    if employment_start is None:
        errors.append("Дата начала работы обязательна")

    if weekly_hours is None:
        weekly_hours = Decimal("40")

    profile = EmployeeProfile(
        employment_start=employment_start or date.today(),
        employment_end=employment_end,
        region_code=region_code,
        weekly_hours=float(weekly_hours),
        workweek_days=sorted(workweek_days),
        tax_mode=tax_mode,
    )

    salary_start = _parse_year_month(ui_state.get("salary_start"), "Период оклада: старт", errors)
    salary_end = _parse_year_month(ui_state.get("salary_end"), "Период оклада: конец", errors)
    base_salary_fulltime = _parse_decimal(
        ui_state.get("base_salary_fulltime"),
        "Оклад full-time",
        errors,
    )

    if salary_start is None:
        errors.append("Период оклада: старт обязателен")
    if base_salary_fulltime is None:
        errors.append("Оклад full-time обязателен")

    salary_periods = [
        SalaryPeriod(
            start_month=salary_start or YearMonth(year=profile.employment_start.year, month=profile.employment_start.month),
            end_month=salary_end,
            base_salary_fulltime=Money(base_salary_fulltime or 0),
            base_salary_type="gross",
        )
    ]

    advance_mode = ui_state.get("advance_mode") or "percent"
    advance_share = _parse_decimal(ui_state.get("advance_share"), "Доля аванса", errors) or Decimal("40")
    advance_day = _parse_int(ui_state.get("advance_day"), "День аванса", errors) or 10
    advance_cutoff_day = _parse_int(
        ui_state.get("advance_cutoff_day"),
        "День отсечки",
        errors,
    ) or 15
    final_day = _parse_int(ui_state.get("final_day"), "День финальной выплаты", errors) or 5
    payday_shift_mode = ui_state.get("payday_shift_mode") or "previous_workday"

    if advance_share < 0 or advance_share > 100:
        errors.append("Доля аванса должна быть от 0 до 100")

    payroll_settings = PayrollSettings(
        advance_day=advance_day,
        final_day=final_day,
        advance_mode=advance_mode,
        advance_percent=Money(advance_share) / Decimal("100"),
        advance_cutoff_day=advance_cutoff_day,
        payday_shift_mode=payday_shift_mode,
    )

    average_months: list[AverageEarningsMonth] = []
    for index, row in enumerate(ui_state.get("average_table") or []):
        if not any(row.get(key) for key in ("month", "included_amount", "fulltime_salary_at_that_moment")):
            continue
        month = _parse_year_month(row.get("month"), f"Средний заработок: месяц (строка {index + 1})", errors)
        included_amount = _parse_decimal(
            row.get("included_amount"),
            f"Средний заработок: сумма (строка {index + 1})",
            errors,
        )
        excluded_calendar_days = _parse_int(
            row.get("excluded_calendar_days") or 0,
            f"Средний заработок: исключённые дни (строка {index + 1})",
            errors,
        )
        fulltime_salary_at_that_moment = _parse_decimal(
            row.get("fulltime_salary_at_that_moment"),
            f"Средний заработок: оклад (строка {index + 1})",
            errors,
        )
        if month and included_amount is not None and fulltime_salary_at_that_moment is not None:
            average_months.append(
                AverageEarningsMonth(
                    month=month,
                    included_amount=Money(included_amount),
                    excluded_calendar_days=excluded_calendar_days or 0,
                    fulltime_salary_at_that_moment=Money(fulltime_salary_at_that_moment),
                )
            )

    leaves: list[LeaveInterval] = []
    for index, row in enumerate(ui_state.get("leave_table") or []):
        if not any(row.get(key) for key in ("start_date", "end_date", "kind")):
            continue
        kind = row.get("kind") or "annual_paid"
        if kind != "annual_paid":
            errors.append(
                f"Отпуска: тип '{kind}' не поддерживается (строка {index + 1})"
            )
        start_date = _parse_date(row.get("start_date"), f"Отпуска: начало (строка {index + 1})", errors)
        end_date = _parse_date(row.get("end_date"), f"Отпуска: конец (строка {index + 1})", errors)
        if start_date and end_date and start_date > end_date:
            errors.append(f"Отпуска: начало позже конца (строка {index + 1})")
        if start_date and end_date:
            leaves.append(
                LeaveInterval(
                    id=row.get("id") or f"leave-{index + 1}",
                    kind=kind,
                    start_date=start_date,
                    end_date=end_date,
                )
            )

    bonuses: list[Bonus] = []
    for index, row in enumerate(ui_state.get("bonus_table") or []):
        if not any(row.get(key) for key in ("name", "amount", "period_start", "period_end")):
            continue
        period_start = _parse_year_month(
            row.get("period_start"),
            f"Премии: период с (строка {index + 1})",
            errors,
        )
        period_end = _parse_year_month(
            row.get("period_end"),
            f"Премии: период по (строка {index + 1})",
            errors,
        )
        amount = _parse_decimal(row.get("amount"), f"Премии: сумма (строка {index + 1})", errors)
        payout_rule = row.get("payout_rule") or "with_final"
        payout_date = _parse_date(
            row.get("payout_date"),
            f"Премии: дата выплаты (строка {index + 1})",
            errors,
        )
        if period_start and period_end and (period_start.year, period_start.month) > (
            period_end.year,
            period_end.month,
        ):
            errors.append(f"Премии: период начала позже конца (строка {index + 1})")
        if payout_rule == "fixed_date" and not payout_date:
            errors.append(f"Премии: требуется дата выплаты (строка {index + 1})")
        if period_start and period_end and amount is not None:
            bonuses.append(
                Bonus(
                    id=row.get("id") or f"bonus-{index + 1}",
                    kind=row.get("kind") or "one_time",
                    period_start=period_start,
                    period_end=period_end,
                    amount=Money(amount),
                    payout_rule=payout_rule,
                    payout_date=payout_date,
                )
            )

    timeline_start = _parse_date(
        ui_state.get("timeline_start"), "Период расчёта: начало", errors
    )
    timeline_end = _parse_date(ui_state.get("timeline_end"), "Период расчёта: конец", errors)
    if timeline_start is None or timeline_end is None:
        errors.append("Период расчёта должен быть заполнен")
    elif timeline_start > timeline_end:
        errors.append("Начало периода расчёта позже конца")
    else:
        for index, leave in enumerate(leaves):
            if leave.start_date < timeline_start or leave.end_date > timeline_end:
                errors.append(
                    f"Отпуска: период должен входить в период расчёта (строка {index + 1})"
                )

    if errors:
        raise ValueError("\n".join(errors))

    try:
        return CalculationInput(
            profile=profile,
            salary_periods=salary_periods,
            average_months=average_months,
            bonuses=bonuses,
            leaves=leaves,
            payroll_settings=payroll_settings,
            start_date=timeline_start or date.today(),
            end_date=timeline_end or date.today(),
        )
    except ValidationError as exc:
        raise ValueError(str(exc)) from exc


def events_to_dataframe(events: list[TimelineEvent]) -> pd.DataFrame:
    import pandas as pd
    rows = []
    for event in events:
        net_amount = event.meta.get("amount_net", event.amount_gross)
        tax = event.meta.get("tax_withheld", Money("0.00"))
        components = ", ".join(event.components)
        if "vacation" in event.components:
            event_type = "vacation"
        elif "salary_advance" in event.components:
            event_type = "advance"
        elif "salary_final" in event.components:
            event_type = "salary"
        elif "bonus" in event.components:
            event_type = "bonus"
        else:
            event_type = "other"
        rows.append(
            {
                "date": event.date.isoformat(),
                "type": event_type,
                "amount_gross": float(event.amount_gross),
                "amount_net": float(net_amount),
                "tax_withheld": float(tax),
                "components": components,
            }
        )
    return pd.DataFrame(rows)


def summary_to_dataframe(summary: list[MonthlySummary]) -> pd.DataFrame:
    import pandas as pd
    rows = []
    for row in summary:
        rows.append(
            {
                "month": row.month,
                "income_gross": float(row.income_gross),
                "income_net": float(row.income_net),
                "ndfl": float(row.ndfl),
                "base_salary_nominal": float(row.base_salary_nominal),
                "delta_vs_nominal": float(row.delta_vs_nominal),
            }
        )
    return pd.DataFrame(rows)


def get_default_average_months(
    leave_start: date,
    monthly_salary: Money,
) -> list[AverageEarningsMonth]:
    period_months = get_average_period_for_leave(leave_start)
    return [
        AverageEarningsMonth(
            month=ym,
            included_amount=monthly_salary,
            excluded_amount=Money("0.00"),
            excluded_calendar_days=0,
            fulltime_salary_at_that_moment=monthly_salary,
        )
        for ym in period_months
    ]
