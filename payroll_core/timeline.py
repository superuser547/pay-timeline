from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from .average import calc_vacation_pay_for_leave
from .calendar import build_calendar
from .models import (
    CalculationInput,
    CalendarDay,
    EmployeeProfile,
    LeaveInterval,
    MonthWorkStats,
    PayrollSettings,
    TimelineEvent,
    VacationSegment,
)
from .ndfl import apply_ndfl_to_events
from .utils import Money, YearMonth, all_dates_of_month, next_month
from .worktime import (
    build_leave_index,
    compute_month_work_stats,
    get_base_salary_fulltime_for_month,
    get_fte,
    is_date_blocked_by_leave,
)


@dataclass(frozen=True)
class MonthlySummary:
    month: str
    income_gross: Money
    income_net: Money
    ndfl: Money
    base_salary_nominal: Money
    delta_vs_nominal: Money


def _all_year_months_between(start: date, end: date) -> list[YearMonth]:
    months: list[YearMonth] = []
    current = YearMonth(year=start.year, month=start.month)
    last = YearMonth(year=end.year, month=end.month)
    while (current.year, current.month) <= (last.year, last.month):
        months.append(current)
        current = next_month(current)
    return months


def split_month_wage_percent(
    month_stats: MonthWorkStats,
    bonuses_for_month: Money,
    settings: PayrollSettings,
) -> tuple[Money, Money]:
    accrual = month_stats.base_wage + bonuses_for_month
    advance = accrual * settings.advance_percent
    final = accrual - advance
    return advance, final


def split_month_wage_proportional(
    profile: EmployeeProfile,
    calendar: dict[date, CalendarDay],
    leaves: list[LeaveInterval],
    month_stats: MonthWorkStats,
    bonuses_for_month: Money,
    settings: PayrollSettings,
) -> tuple[Money, Money]:
    ym = month_stats.month
    cutoff_day = settings.advance_cutoff_day

    days_in_month = all_dates_of_month(ym)
    hours_per_day = profile.weekly_hours / len(profile.workweek_days)
    leaves_by_date = build_leave_index(leaves)

    worked_hours_1 = 0.0
    worked_hours_2 = 0.0

    for current_date in days_in_month:
        bucket = "first" if current_date.day <= cutoff_day else "second"
        cal_info = calendar.get(current_date)
        if cal_info and cal_info.is_working and current_date.weekday() in profile.workweek_days:
            if not is_date_blocked_by_leave(current_date, leaves_by_date):
                if bucket == "first":
                    worked_hours_1 += hours_per_day
                else:
                    worked_hours_2 += hours_per_day

    total_worked_hours = worked_hours_1 + worked_hours_2
    if total_worked_hours == 0:
        return Money("0.00"), Money("0.00")

    accrual = month_stats.base_wage + bonuses_for_month
    advance_share = Decimal(worked_hours_1) / Decimal(total_worked_hours)
    advance = accrual * advance_share
    final = accrual - advance
    return advance, final


def normalize_payday(
    base_date: date,
    calendar: dict[date, CalendarDay],
    shift_mode: str,
) -> date:
    if shift_mode == "none":
        return base_date
    if shift_mode == "previous_workday":
        current = base_date
        while current in calendar and not calendar[current].is_working:
            current -= timedelta(days=1)
        return current
    if shift_mode == "next_workday":
        current = base_date
        while current in calendar and not calendar[current].is_working:
            current += timedelta(days=1)
        return current
    raise ValueError("Unknown shift_mode")


def calc_vacation_payment_event(
    leave: LeaveInterval,
    segments: list[VacationSegment],
    calendar: dict[date, CalendarDay],
    settings: PayrollSettings,
) -> TimelineEvent:
    total_vacation_pay = sum((seg.vacation_pay for seg in segments), Money("0.00"))
    base_date = leave.start_date - timedelta(days=3)
    payday = normalize_payday(base_date, calendar, settings.payday_shift_mode)

    return TimelineEvent(
        date=payday,
        amount_gross=total_vacation_pay,
        components=["vacation"],
        month_related=None,
        meta={"leave_id": leave.id},
    )


def build_monthly_summary(
    events: list[TimelineEvent],
    input_data: CalculationInput,
) -> list[MonthlySummary]:
    summaries: dict[str, MonthlySummary] = {}
    fte = get_fte(input_data.profile)

    for event in events:
        ym_key = f"{event.date.year:04d}-{event.date.month:02d}"
        if ym_key not in summaries:
            ym = YearMonth(year=event.date.year, month=event.date.month)
            base_salary_fulltime = get_base_salary_fulltime_for_month(
                ym,
                input_data.salary_periods,
            )
            base_salary_nominal = base_salary_fulltime * fte
            summaries[ym_key] = MonthlySummary(
                month=ym_key,
                income_gross=Money("0.00"),
                income_net=Money("0.00"),
                ndfl=Money("0.00"),
                base_salary_nominal=base_salary_nominal,
                delta_vs_nominal=Money("0.00"),
            )

        summary = summaries[ym_key]
        income_net = event.meta.get("amount_net", event.amount_gross)
        ndfl = event.meta.get("tax_withheld", Money("0.00"))
        summaries[ym_key] = MonthlySummary(
            month=summary.month,
            income_gross=summary.income_gross + event.amount_gross,
            income_net=summary.income_net + income_net,
            ndfl=summary.ndfl + ndfl,
            base_salary_nominal=summary.base_salary_nominal,
            delta_vs_nominal=summary.delta_vs_nominal,
        )

    for month_key, summary in list(summaries.items()):
        nominal_tax = Money("0.00")
        if input_data.profile.tax_mode != "none":
            nominal_tax = summary.base_salary_nominal * input_data.profile.tax_rate
        delta_vs_nominal = summary.income_net - (summary.base_salary_nominal - nominal_tax)
        summaries[month_key] = MonthlySummary(
            month=summary.month,
            income_gross=summary.income_gross,
            income_net=summary.income_net,
            ndfl=summary.ndfl,
            base_salary_nominal=summary.base_salary_nominal,
            delta_vs_nominal=delta_vs_nominal,
        )

    return [summaries[key] for key in sorted(summaries.keys())]


def build_warnings(events: list[TimelineEvent], input_data: CalculationInput) -> list[str]:
    warnings: list[str] = []
    settings = input_data.payroll_settings

    if settings.final_day > 15:
        warnings.append("Окончательная выплата позже 15-го числа месяца.")

    if input_data.leaves and not input_data.average_months:
        warnings.append("Нет данных по среднему заработку для расчета отпускных.")

    return warnings


def calculate_timeline(input_data: CalculationInput) -> list[TimelineEvent]:
    calendar = build_calendar(
        input_data.start_date,
        input_data.end_date,
        input_data.profile.region_code,
    )

    year_months = _all_year_months_between(input_data.start_date, input_data.end_date)
    month_stats_by_ym: dict[YearMonth, MonthWorkStats] = {}
    for ym in year_months:
        stats = compute_month_work_stats(
            profile=input_data.profile,
            calendar=calendar,
            leaves=input_data.leaves,
            ym=ym,
        )
        month_stats_by_ym[ym] = stats

    vacation_events: list[TimelineEvent] = []
    for leave in input_data.leaves:
        if leave.kind != "annual_paid":
            continue
        segments = calc_vacation_pay_for_leave(
            leave=leave,
            calendar=calendar,
            average_months=input_data.average_months,
            salary_periods=input_data.salary_periods,
        )
        event = calc_vacation_payment_event(
            leave=leave,
            segments=segments,
            calendar=calendar,
            settings=input_data.payroll_settings,
        )
        vacation_events.append(event)

    bonuses_by_month: dict[YearMonth, Money] = defaultdict(lambda: Money("0.00"))
    for bonus in input_data.bonuses:
        if bonus.payout_rule == "with_final":
            ym = bonus.period_end
            bonuses_by_month[ym] += bonus.amount

    payroll_events: list[TimelineEvent] = []
    for ym in year_months:
        stats = month_stats_by_ym[ym]
        bonuses_for_month = bonuses_by_month.get(ym, Money("0.00"))

        if input_data.payroll_settings.advance_mode == "percent":
            advance_amount, final_amount = split_month_wage_percent(
                month_stats=stats,
                bonuses_for_month=bonuses_for_month,
                settings=input_data.payroll_settings,
            )
        else:
            advance_amount, final_amount = split_month_wage_proportional(
                profile=input_data.profile,
                calendar=calendar,
                leaves=input_data.leaves,
                month_stats=stats,
                bonuses_for_month=bonuses_for_month,
                settings=input_data.payroll_settings,
            )

        raw_adv_date = date(ym.year, ym.month, input_data.payroll_settings.advance_day)
        adv_date = normalize_payday(
            raw_adv_date,
            calendar,
            input_data.payroll_settings.payday_shift_mode,
        )
        payroll_events.append(
            TimelineEvent(
                date=adv_date,
                amount_gross=advance_amount,
                components=["salary_advance"],
                month_related=ym,
            )
        )

        next_ym = next_month(ym)
        raw_final_date = date(
            next_ym.year,
            next_ym.month,
            input_data.payroll_settings.final_day,
        )
        final_date = normalize_payday(
            raw_final_date,
            calendar,
            input_data.payroll_settings.payday_shift_mode,
        )
        payroll_events.append(
            TimelineEvent(
                date=final_date,
                amount_gross=final_amount,
                components=["salary_final", "bonus"],
                month_related=ym,
            )
        )

    fixed_bonus_events: list[TimelineEvent] = []
    for bonus in input_data.bonuses:
        if bonus.payout_rule == "fixed_date" and bonus.payout_date:
            payout_date = normalize_payday(
                bonus.payout_date,
                calendar,
                input_data.payroll_settings.payday_shift_mode,
            )
            fixed_bonus_events.append(
                TimelineEvent(
                    date=payout_date,
                    amount_gross=bonus.amount,
                    components=["bonus"],
                    month_related=bonus.period_end,
                    meta={"bonus_id": bonus.id},
                )
            )

    events = payroll_events + vacation_events + fixed_bonus_events
    events = [
        event
        for event in events
        if input_data.start_date <= event.date <= input_data.end_date
    ]
    events.sort(key=lambda event: event.date)

    if input_data.profile.tax_mode == "none":
        for event in events:
            event.meta["amount_net"] = event.amount_gross
        return events

    return apply_ndfl_to_events(events, input_data.profile)
