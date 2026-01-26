from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

from .utils import Money, YearMonth


class EmployeeProfile(BaseModel):
    """Профиль сотрудника с датами занятости, регионом и режимом налогообложения."""

    employment_start: date
    employment_end: date | None = None

    region_code: str = "RU"
    weekly_hours: float = 40.0
    workweek_days: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4])

    tax_mode: Literal["none", "progressive_2025"] = "progressive_2025"
    tax_rate: Decimal = Decimal("0.13")


class SalaryPeriod(BaseModel):
    """Интервал действия оклада с указанием типа суммы (gross/net)."""

    start_month: YearMonth
    end_month: YearMonth | None = None
    base_salary_fulltime: Money
    base_salary_type: Literal["gross", "net"] = "gross"


class AverageEarningsMonth(BaseModel):
    """Начисления конкретного месяца для расчета среднего заработка."""

    month: YearMonth
    included_amount: Money
    excluded_amount: Money = Money("0.00")
    excluded_calendar_days: int = 0
    fulltime_salary_at_that_moment: Money


class Bonus(BaseModel):
    """Премия с периодом, правилами распределения и датой выплаты."""

    id: str
    kind: Literal["monthly", "quarterly", "annual", "one_time"]
    period_start: YearMonth
    period_end: YearMonth
    amount: Money
    include_in_average: bool = True
    distribution: Literal["whole_to_month", "spread_over_period"] = "whole_to_month"

    payout_rule: Literal["with_final", "fixed_date"] = "with_final"
    payout_date: date | None = None


class LeaveInterval(BaseModel):
    """Интервал отпуска или иного отсутствия с типом и границами дат."""

    id: str
    kind: Literal["annual_paid", "unpaid", "sick", "other"]
    start_date: date
    end_date: date


class PayrollSettings(BaseModel):
    """Настройки дат и правил распределения выплат по авансу и окончательному расчету."""

    advance_day: int
    final_day: int

    advance_mode: Literal["percent", "proportional"] = "percent"
    advance_percent: Decimal = Decimal("0.40")
    advance_cutoff_day: int = 15

    payday_shift_mode: Literal["none", "previous_workday", "next_workday"] = "previous_workday"


class CalendarDay(BaseModel):
    """Информация о календарном дне: рабочий статус и причины нерабочего дня."""

    date: date
    is_working: bool
    is_holiday: bool
    is_weekend: bool


class MonthWorkStats(BaseModel):
    """Сводка нормы и фактически отработанных часов за месяц с расчетом ставки."""

    month: YearMonth
    norm_hours: float
    worked_hours: float
    hourly_rate: Money
    base_wage: Money


class VacationSegment(BaseModel):
    """Часть отпуска, приходящаяся на конкретный месяц, с расчетом отпускных."""

    leave_id: str
    month: YearMonth
    calendar_days_total: int
    holidays_inside: int
    payable_days: int
    vacation_pay: Money


class TimelineEvent(BaseModel):
    """Событие выплаты с суммой и деталями компонентов начисления."""

    date: date
    amount_gross: Money
    components: list[str]
    month_related: YearMonth | None = None
    meta: dict[str, Any] = Field(default_factory=dict)


class CalculationInput(BaseModel):
    """Полный входной набор данных для расчета таймлайна выплат."""

    profile: EmployeeProfile
    salary_periods: list[SalaryPeriod]
    average_months: list[AverageEarningsMonth]
    bonuses: list[Bonus]
    leaves: list[LeaveInterval]
    payroll_settings: PayrollSettings

    start_date: date
    end_date: date
