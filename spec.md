# Payroll Timeline Engine (RU / ТК РФ) — `spec.md`

> Черновая спецификация расчётного ядра для приложения (Reflex‑фронт будет описан отдельно).  
> Документ описывает доменную модель, входные данные и алгоритмы расчёта графика выплат зарплаты, отпускных и премий по российскому трудовому законодательству.

---

## 1. Цель и область применения

### 1.1. Назначение

Система должна:

- рассчитывать **помесячный доход** сотрудника (оклад, отпускные, премии и пр.) пропорционально отработанному времени;
- разносить начисления по **конкретным датам выплат** (аванс, окончательный расчёт, отпускные, премии);
- строить **timeline/календарь выплат** и позволять экспортировать его в CSV/Excel;
- помогать анализировать, **в какие периоды отпуск финансово выгоднее/невыгоднее**.

Основное назначение — **личное финансовое планирование**, а не бухгалтерский учёт. Однако формулы максимально приближены к требованиям ТК РФ и Постановления Правительства РФ № 540 (новый порядок расчёта среднего заработка).

### 1.2. Ограничения и дисклеймер

- Система **не является** официальной бухгалтерской программой и может использоваться только как ориентир.
- Юридически значимые расчёты должны подтверждаться профессиональным бухгалтером/юристом.
- Реализуем **типовые кейсы**:
  - один работник;
  - основное место работы;
  - ежемесячный оклад (возможна переменная и разовая премия);
  - стандартная 5‑дневная рабочая неделя (при проектировании заложить возможность расширения).
- Налоги (НДФЛ) считаются по прогрессивной шкале, действующей с 2025 года (пять ставок 13/15/18/20/22% с порогами 2,4 / 5 / 20 / 50 млн ₽ в год); страховые взносы пока не учитываются.
- Актуальность: спецификация опирается на законодательство РФ по состоянию на январь 2026 года и должна обновляться при изменении ТК РФ, НК РФ и связанных подзаконных актов.

---

## 2. Базовые определения

Чтобы не спорить в коде и документации, фиксируем термины:

- **Календарный день** — дни календаря (1–31 число месяца), включая выходные и праздники.
- **Рабочий день** — день, который в производственном календаре (isDayOff) отмечен как рабочий.
- **Норма рабочего времени (norm_hours)** — количество часов, которое работник должен отработать в месяце при своей норме (например, 40 ч/нед).
- **Фактически отработанное время (worked_hours)** — сумма часов, отработанных работником в месяце с учётом отпусков, неоплачиваемых периодов и т.п.
- **Оклад (base salary)** — фиксированная месячная сумма при полной занятости.
- **Ставка занятости (FTE)** — доля от полной занятости: `FTE = weekly_hours / 40`.
- **Начисления, входящие в средний заработок** — оклад, надбавки, премии и т.п., которые учитываются для расчёта отпускных (по ПП РФ № 540).
- **Отпускные** — сумма, выплачиваемая за период ежегодного оплачиваемого отпуска, считающаяся по среднему дневному заработку (СДЗ).
- **СДЗ** — средний дневной заработок.

---

## 3. Внешние зависимости

### 3.1. Производственный календарь / `isDayOff`

Используем API и/или Python‑библиотеку `isdayoff`:

- для каждого дня получаем тип:
  - рабочий,
  - выходной,
  - нерабочий праздничный день,
  - сокращённый день (для норм времени можно учесть, но на первом этапе можно игнорировать);
- на основе этого строим:
  - норму рабочих дней и часов по месяцам,
  - статус дней в отпуске (обычный выходной vs праздничный день),
  - сдвиг дат выплат, попавших на выходной/праздник (опционально).

Инкапсулируем работу с календарём во вспомогательном модуле, чтобы можно было заменить поставщика данных.

---

## 4. Модель данных

Синтаксис — псевдо‑Python (`dataclass`‑style). В реализации может быть использован Pydantic.

### 4.1. Базовые типы

```python
Date      # календарная дата (datetime.date)
YearMonth # (year: int, month: int)
Money     # Decimal, рубли с копейками
Percent   # float или Decimal от 0 до 1
```

### 4.2. Профиль сотрудника

```python
@dataclass
class EmployeeProfile:
    employment_start: Date
    employment_end: Date | None  # если None — работает по настоящее время

    region_code: str  # "RU" (на будущее разные страны)
    weekly_hours: float  # напр. 40, 30, 20
    workweek_days: list[int] = field(default_factory=lambda: [0, 1, 2, 3, 4])
    # 0=Monday ... 6=Sunday; базовый кейс — 5/2

    # Налоги — опционально, для модели "на руки"
    tax_mode: Literal["none", "progressive_2025"] = "progressive_2025"
    # tax_mode="none" — только расчёт брутто; "progressive_2025" — НДФЛ по прогрессивной шкале 2025+ для резидента РФ
    tax_rate: Percent = Decimal("0.13")  # зарезервировано под возможные плоские режимы или старые периоды
```

### 4.3. История и расписание ставок/окладов

```python
@dataclass
class SalaryPeriod:
    start_month: YearMonth
    end_month: YearMonth | None  # None = бессрочно
    base_salary_fulltime: Money  # оклад при 40 ч/нед в брутто (до НДФЛ)
    base_salary_type: Literal["gross", "net"] = "gross"  # как задаёт пользователь: до или после НДФЛ

```

Ставка занятости на конкретный период:

```python
def get_fte(profile: EmployeeProfile) -> Decimal:
    return Decimal(profile.weekly_hours) / Decimal(40)
```

Фактический номинальный оклад за месяц `Ym`:

```python
salary_nominal(Ym) = base_salary_fulltime(Ym) * FTE
```

### 4.4. История начислений (для среднего заработка)

История хранится поквартально/помесячно, минимум за последние 12 месяцев; можно шире.

```python
@dataclass
class AverageEarningsMonth:
    month: YearMonth

    # Сумма начислений, ВХОДЯЩИХ в средний заработок (после отбрасывания матпомощи и т.п.)
    included_amount: Money

    # Сумма, исключаемая из среднего (для инфы; в расчётах не используется)
    excluded_amount: Money = Money("0.00")

    # Кол-во календарных дней в месяце, которые нужно исключить
    # (больничные, учебные отпуска, периоды сохранения среднего по другим правилам и т.п.)
    excluded_calendar_days: int = 0

    # Для пересчёта при повышении оклада:
    fulltime_salary_at_that_moment: Money  # оклад на момент начислений (если известен)
```

### 4.5. Премии и разовые выплаты

```python
@dataclass
class Bonus:
    id: str
    kind: Literal["monthly", "quarterly", "annual", "one_time"]
    period_start: YearMonth
    period_end: YearMonth  # для monthly period_start == period_end
    amount: Money
    # Входит ли в средний заработок и по какому правилу распределяется (целиком/по месяцам)
    include_in_average: bool = True
    distribution: Literal["whole_to_month", "spread_over_period"] = "whole_to_month"

    # Правило фактической выплаты
    payout_rule: Literal["with_final", "fixed_date"] = "with_final"
    payout_date: Date | None = None  # если payout_rule == "fixed_date"
```

Ежемесячные премии можно **не хранить отдельно**, а сразу включать в `included_amount` нужного месяца. Разовые — через `Bonus`.

### 4.6. Отпуска и другие периоды

```python
@dataclass
class LeaveInterval:
    id: str
    kind: Literal["annual_paid", "unpaid", "sick", "other"]
    start_date: Date  # включительно
    end_date: Date    # включительно
```

На первом этапе используется только `kind="annual_paid"`; остальные — задел на будущее.

### 4.7. Настройки выплат

```python
@dataclass
class PayrollSettings:
    # День месяца для аванса и окончательной выплаты
    advance_day: int  # напр. 25
    final_day: int    # напр. 10 (следующего месяца)

    # Стратегия распределения между авансом и окончательной
    advance_mode: Literal["percent", "proportional"] = "percent"
    advance_percent: Percent = Decimal("0.40")  # если mode == "percent"

    # Дата, до которой считаем аванс пропорционально (если mode == "proportional")
    # Например, 15 — значит в аванс идут дни месяца до 15‑го включительно
    advance_cutoff_day: int = 15

    # Сдвигать ли выплаты, попавшие на выходной/праздник
    payday_shift_mode: Literal["none", "previous_workday", "next_workday"] = "previous_workday"
```

### 4.8. Внутренние сущности расчёта

```python
@dataclass
class CalendarDay:
    date: Date
    is_working: bool
    is_holiday: bool  # нерабочий праздничный (по ТК РФ)
    is_weekend: bool  # суббота/воскресенье

@dataclass
class MonthWorkStats:
    month: YearMonth
    norm_hours: float
    worked_hours: float
    hourly_rate: Money
    base_wage: Money  # только за фактически отработанное время (без отпускных и премий)

@dataclass
class VacationSegment:
    leave_id: str
    month: YearMonth
    calendar_days_total: int   # календ. дни отпуска в этом месяце
    holidays_inside: int       # праздники по ТК внутри отпуска
    payable_days: int          # calendar_days_total - holidays_inside
    vacation_pay: Money        # SDZ * payable_days

@dataclass
class TimelineEvent:
    date: Date
    amount_gross: Money
    components: list[str]  # ["salary_advance", "salary_final", "vacation", "bonus", ...]
    month_related: YearMonth | None
    meta: dict[str, Any] = field(default_factory=dict)  # произвольная доп. инфа
```

---

## 5. Алгоритмы

### 5.1. Календарь и норма рабочего времени

#### 5.1.1. Построение календаря

Псевдокод:

```python
def build_calendar(start: Date, end: Date, region_code: str) -> dict[Date, CalendarDay]:
    days = {}
    for current_date in date_range(start, end):
        isdayoff_code = isdayoff_api_get(current_date, region_code)
        # Условные коды, реальные зависят от API:
        # 0 — рабочий, 1 — выходной, 2 — праздник, 4 — сокращенный рабочий, и т.д.

        days[current_date] = CalendarDay(
            date=current_date,
            is_working=(isdayoff_code == 0),
            is_holiday=(isdayoff_code == 2),
            is_weekend=(current_date.weekday() >= 5)  # суббота/воскресенье
        )
    return days
```

#### 5.1.2. Расчёт нормы часов и фактически отработанного времени

```python
def compute_month_work_stats(
    profile: EmployeeProfile,
    calendar: dict[Date, CalendarDay],
    leaves: list[LeaveInterval],
    ym: YearMonth
) -> MonthWorkStats:
    days_in_month = all_dates_of_month(ym)
    hours_per_day = profile.weekly_hours / len(profile.workweek_days)
    fte = get_fte(profile)

    leaves_by_date = build_leave_index(leaves)  # date -> list[LeaveInterval]

    norm_hours = 0.0
    worked_hours = 0.0

    for d in days_in_month:
        cal_info = calendar[d]

        if cal_info.is_working and d.weekday() in profile.workweek_days:
            # День входит в норму
            norm_hours += hours_per_day

            # Проверяем, не в отпуске ли сотрудник или в другом нерабочем периоде
            if not is_date_blocked_by_leave(d, leaves_by_date):
                worked_hours += hours_per_day

    base_salary_fulltime = get_base_salary_fulltime_for_month(ym)
    salary_nominal = base_salary_fulltime * fte

    hourly_rate = salary_nominal / norm_hours if norm_hours > 0 else Money("0.00")
    base_wage = hourly_rate * worked_hours

    return MonthWorkStats(
        month=ym,
        norm_hours=norm_hours,
        worked_hours=worked_hours,
        hourly_rate=hourly_rate,
        base_wage=base_wage,
    )
```

---

### 5.2. Средний заработок и отпускные

#### 5.2.1. Определение расчётного периода

Для отпуска, начинающегося в месяце `T0 (YearMonth)`:

```python
def get_average_period_for_leave(start_date: Date) -> list[YearMonth]:
    ym_start_leave = year_month(start_date)
    # 12 месяцев до месяца начала отпуска
    return last_12_months_before(ym_start_leave)
```

Если сотрудник работает < 12 месяцев, берём фактически доступные месяцы.

#### 5.2.2. Подготовка данных по начислениям

```python
def prepare_average_earnings(
    average_months: list[AverageEarningsMonth],
    salary_periods: list[SalaryPeriod],
    current_fulltime_salary: Money
) -> tuple[Money, float]:
    """
    Возвращает:
      sum_avg      — скорректированная сумма начислений
      days_in_per  — количество дней в расчётном периоде (для деления)
    """
    sum_avg = Money("0.00")
    total_days_equiv = 0.0

    for m in average_months:
        fulltime_at_that_moment = m.fulltime_salary_at_that_moment or current_fulltime_salary
        coef = current_fulltime_salary / fulltime_at_that_moment if fulltime_at_that_moment > 0 else 1

        adjusted_amount = m.included_amount * coef
        sum_avg += adjusted_amount

        total_calendar_days = days_in_calendar_month(m.month)
        excluded_days = min(m.excluded_calendar_days, total_calendar_days)
        worked_cal_days = total_calendar_days - excluded_days

        if worked_cal_days == total_calendar_days:
            # месяц полностью отработан
            days_equiv = 29.3
        else:
            # недоотработанный месяц
            days_equiv = 29.3 / total_calendar_days * worked_cal_days

        total_days_equiv += days_equiv

    return sum_avg, total_days_equiv
```

#### 5.2.3. Средний дневной заработок (СДЗ)

```python
def calc_average_daily_earnings(
    average_months: list[AverageEarningsMonth],
    salary_periods: list[SalaryPeriod],
    leave_start_date: Date
) -> Money:
    period_months = get_average_period_for_leave(leave_start_date)
    months_data = filter_average_months(average_months, period_months)

    current_fulltime_salary = get_fulltime_salary_on_date(salary_periods, leave_start_date)

    sum_avg, days_in_per = prepare_average_earnings(
        months_data,
        salary_periods,
        current_fulltime_salary
    )

    if days_in_per <= 0:
        # fallback — нет данных: использовать оклад
        # SDZ = текущий оклад / 29.3
        return current_fulltime_salary / Decimal("29.3")

    return sum_avg / Decimal(days_in_per)
```

#### 5.2.4. Разбиение отпуска по месяцам и расчёт отпускных

```python
def split_leave_into_segments(
    leave: LeaveInterval,
    calendar: dict[Date, CalendarDay]
) -> list[VacationSegment]:
    segments = []
    current = leave.start_date

    while current <= leave.end_date:
        ym = year_month(current)
        month_end = end_of_month(ym)
        segment_end = min(month_end, leave.end_date)

        dates = date_range(current, segment_end)
        calendar_days_total = len(dates)
        holidays_inside = sum(1 for d in dates if calendar[d].is_holiday)
        payable_days = calendar_days_total - holidays_inside

        # vacation_pay заполним позже после вычисления SDZ
        segments.append(
            VacationSegment(
                leave_id=leave.id,
                month=ym,
                calendar_days_total=calendar_days_total,
                holidays_inside=holidays_inside,
                payable_days=payable_days,
                vacation_pay=Money("0.00"),
            )
        )

        current = segment_end + timedelta(days=1)

    return segments


def calc_vacation_pay_for_leave(
    leave: LeaveInterval,
    calendar: dict[Date, CalendarDay],
    average_months: list[AverageEarningsMonth],
    salary_periods: list[SalaryPeriod]
) -> list[VacationSegment]:
    segments = split_leave_into_segments(leave, calendar)
    sdz = calc_average_daily_earnings(average_months, salary_periods, leave.start_date)

    for seg in segments:
        seg.vacation_pay = sdz * seg.payable_days

    return segments
```

---

### 5.3. Распределение похед месячной зарплаты на аванс и окончательную выплату

#### 5.3.1. Вариант 1: процентный аванс

```python
def split_month_wage_percent(
    month_stats: MonthWorkStats,
    bonuses_for_month: Money,
    settings: PayrollSettings
) -> tuple[Money, Money]:
    """
    Возвращает (advance_amount, final_amount) по месяцу month_stats.month.
    """
    accrual = month_stats.base_wage + bonuses_for_month
    advance = accrual * settings.advance_percent
    final = accrual - advance
    return advance, final
```

#### 5.3.2. Вариант 2: пропорционально отработанным дням/часам

Упрощённый вариант: считаем **долю времени до даты “границы аванса”**.

```python
def split_month_wage_proportional(
    profile: EmployeeProfile,
    calendar: dict[Date, CalendarDay],
    leaves: list[LeaveInterval],
    month_stats: MonthWorkStats,
    bonuses_for_month: Money,
    settings: PayrollSettings
) -> tuple[Money, Money]:
    ym = month_stats.month
    cutoff_day = settings.advance_cutoff_day

    days_in_month = all_dates_of_month(ym)
    hours_per_day = profile.weekly_hours / len(profile.workweek_days)
    leaves_by_date = build_leave_index(leaves)

    worked_hours_1 = 0.0
    worked_hours_2 = 0.0

    for d in days_in_month:
        if d.day <= cutoff_day:
            bucket = "first"
        else:
            bucket = "second"

        cal_info = calendar[d]
        if cal_info.is_working and d.weekday() in profile.workweek_days:
            if not is_date_blocked_by_leave(d, leaves_by_date):
                if bucket == "first":
                    worked_hours_1 += hours_per_day
                else:
                    worked_hours_2 += hours_per_day

    total_worked_hours = worked_hours_1 + worked_hours_2
    if total_worked_hours == 0:
        return Money("0.00"), Money("0.00")

    accrual = month_stats.base_wage + bonuses_for_month

    # Доля аванса = доля часов до cut‑off
    advance_share = Decimal(worked_hours_1) / Decimal(total_worked_hours)
    advance = accrual * advance_share
    final = accrual - advance

    return advance, final
```

---

### 5.4. Даты выплат и сдвиги с учётом выходных/праздников

```python
def normalize_payday(
    base_date: Date,
    calendar: dict[Date, CalendarDay],
    shift_mode: Literal["none", "previous_workday", "next_workday"]
) -> Date:
    if shift_mode == "none":
        return base_date

    if shift_mode == "previous_workday":
        d = base_date
        while not calendar[d].is_working:
            d -= timedelta(days=1)
        return d

    if shift_mode == "next_workday":
        d = base_date
        while not calendar[d].is_working:
            d += timedelta(days=1)
        return d

    raise ValueError("Unknown shift_mode")
```

Дефолтное поведение — **сдвиг на предыдущий рабочий день**, если дата выплаты попадает на выходной/праздник.

---

### 5.5. Выплата отпускных

Дата выплаты отпускных:

- не позднее чем за 3 календарных дня до начала отпуска;
- если выплата попадает на выходной/праздник — применяем тот же `payday_shift_mode`.

```python
def calc_vacation_payment_event(
    leave: LeaveInterval,
    segments: list[VacationSegment],
    calendar: dict[Date, CalendarDay],
    settings: PayrollSettings
) -> TimelineEvent:
    total_vacation_pay = sum(seg.vacation_pay for seg in segments)
    base_date = leave.start_date - timedelta(days=3)
    payday = normalize_payday(base_date, calendar, settings.payday_shift_mode)

    return TimelineEvent(
        date=payday,
        amount_gross=total_vacation_pay,
        components=["vacation"],
        month_related=None,  # можно указать месяц начала отпуска
        meta={"leave_id": leave.id},
    )
```

### 5.6. Расчёт НДФЛ по прогрессивной шкале (с 2025 года)

#### 5.6.1. Прогрессивная шкала для зарплаты, отпускных и больничных

Для доходов резидентов РФ в виде заработной платы, отпускных и больничных с 2025 года действует пятиступенчатая шкала НДФЛ:

- до 2,4 млн ₽ в год включительно — 13%;
- свыше 2,4 млн ₽ до 5 млн ₽ включительно — 15%;
- свыше 5 млн ₽ до 20 млн ₽ включительно — 18%;
- свыше 20 млн ₽ до 50 млн ₽ включительно — 20%;
- свыше 50 млн ₽ в год — 22%.

Спецификация использует стандартное представление в виде функции «итоговый налог с начала года от налоговой базы» `Tax(base)` (по НК РФ, п. 6 ст. 210 и разъяснениям ФНС/Контура). Для зарплатных доходов применяются готовые формулы с фиксированными ступенчатыми константами (числа округлены до рублей):

```python
def calc_ndfl_total_for_base(base: Money) -> Money:
    # base — суммарный доход с начала календарного года (зарплата + отпускные + больничные),
    # Money — Decimal в рублях.
    # Возвращает НДФЛ (Money) с начала года до этой базы без учёта вычетов.

    b = base  # для краткости

    T1 = Decimal("2400000")   # 2,4 млн ₽
    T2 = Decimal("5000000")   # 5 млн ₽
    T3 = Decimal("20000000")  # 20 млн ₽
    T4 = Decimal("50000000")  # 50 млн ₽

    if b <= T1:
        return b * Decimal("0.13")
    elif b <= T2:
        # 13% с 2,4 млн = 312 000 ₽
        return (b - T1) * Decimal("0.15") + Decimal("312000")
    elif b <= T3:
        # 13% с 2,4 млн + 15% с (5 - 2,4) млн = 702 000 ₽
        return (b - T2) * Decimal("0.18") + Decimal("702000")
    elif b <= T4:
        # 702 000 + 18% с (20 - 5) млн = 3 402 000 ₽
        return (b - T3) * Decimal("0.20") + Decimal("3402000")
    else:
        # 3 402 000 + 20% с (50 - 20) млн = 9 402 000 ₽
        return (b - T4) * Decimal("0.22") + Decimal("9402000")
```

Округление налога до полных рублей выполняется на уровне прикладного кода по правилам НК РФ (п. 6 ст. 52 НК — до целого рубля).

#### 5.6.2. Применение НДФЛ к событиям таймлайна

Налог удерживается с доходов по мере их выплаты, но прогрессивная шкала рассчитывается от накопленной базы с начала календарного года.

Подход ядра:

1. На этапе формирования событий `TimelineEvent` все суммы трактуются как брутто (до НДФЛ).
2. На шаге пост-обработки мы проходим по всем событиям в хронологическом порядке, помесячно/погодично, и для каждого рассчитываем "увеличение налога" по сравнению с предыдущими событиями.

```python
TAXABLE_COMPONENTS = {"salary_advance", "salary_final", "vacation", "bonus"}

def is_taxable_event(event: TimelineEvent) -> bool:
    return any(c in TAXABLE_COMPONENTS for c in event.components)


def apply_ndfl_to_events(
    events: list[TimelineEvent],
    profile: EmployeeProfile,
) -> list[TimelineEvent]:
    """
    Модифицирует события: добавляет meta["tax_withheld"] и meta["amount_net"].
    Предполагаем, что profile.tax_mode == "progressive_2025" и сотрудник — резидент РФ.
    """
    # 1. Сортировка по дате
    events_sorted = sorted(events, key=lambda e: e.date)

    current_year = None
    cumulative_base = Money("0.00")
    cumulative_tax = Money("0.00")

    for e in events_sorted:
        year = e.date.year
        if year != current_year:
            # Новый налоговый год — обнуляем накопления
            current_year = year
            cumulative_base = Money("0.00")
            cumulative_tax = Money("0.00")

        if is_taxable_event(e):
            base_before = cumulative_base
            base_after = base_before + e.amount_gross

            total_tax_after = calc_ndfl_total_for_base(base_after)
            tax_for_event = total_tax_after - cumulative_tax

            # Обновляем накопления
            cumulative_base = base_after
            cumulative_tax = total_tax_after

            e.meta["tax_withheld"] = tax_for_event
            e.meta["amount_net"] = e.amount_gross - tax_for_event
        else:
            e.meta["tax_withheld"] = Money("0.00")
            e.meta["amount_net"] = e.amount_gross

    return events_sorted
```

Таким образом, к концу года сумма `tax_withheld` по всем событиям будет совпадать с `calc_ndfl_total_for_base` от годовой базы.

#### 5.6.3. Ввод дохода "до налога" и "после налога"

Поле `SalaryPeriod.base_salary_type` позволяет пользователю указать, как он вводит оклад:

- `"gross"` — оклад задаётся в брутто (до НДФЛ). Это основной и рекомендуемый режим.
- `"net"` — оклад задаётся в нетто (на руки).

Расчётное ядро работает только с брутто. Поэтому при загрузке и подготовке данных к расчёту приложение должно:

1. Для `base_salary_type="gross"` — использовать `base_salary_fulltime` как есть.
2. Для `base_salary_type="net"` — выполнить обратный расчёт брутто-оклада из нетто:

   - предположить, что зарплата стабильна в течение года;
   - подобрать такой годовой брутто-доход `G`, для которого выполняется
     `G - Tax(G) ≈ G_net`, где `Tax` — функция из п. 5.6.1, а `G_net` — годовой нетто-доход;
   - учитывая кусочно-линейный характер `Tax`, решить уравнение по каждой ступени шкалы (в большинстве бытовых кейсов зарплата попадает в первую ступень до 2,4 млн ₽, где обратная формула тривиальна: `gross = net / (1 - 0.13)`).

Точные детали реализации обратного расчёта остаются на уровне вспомогательного слоя (адаптер ввода); спецификация фиксирует лишь то, что внутри расчётного ядра все суммы считаются в брутто, а нетто формируется после применения НДФЛ к событиям таймлайна.

---

## 6. Главная функция `calculate_timeline`

### 6.1. Входные данные

```python
@dataclass
class CalculationInput:
    profile: EmployeeProfile
    salary_periods: list[SalaryPeriod]
    average_months: list[AverageEarningsMonth]
    bonuses: list[Bonus]
    leaves: list[LeaveInterval]
    payroll_settings: PayrollSettings

    # Период моделирования:
    start_date: Date
    end_date: Date
```

### 6.2. Псевдокод

```python
def calculate_timeline(input: CalculationInput) -> list[TimelineEvent]:
    # 1. Календарь
    calendar = build_calendar(input.start_date, input.end_date, input.profile.region_code)

    # 2. Месячные статистики по работе
    year_months = all_year_months_between(input.start_date, input.end_date)
    month_stats_by_ym: dict[YearMonth, MonthWorkStats] = {}

    for ym in year_months:
        stats = compute_month_work_stats(
            profile=input.profile,
            calendar=calendar,
            leaves=input.leaves,
            ym=ym,
        )
        month_stats_by_ym[ym] = stats

    # 3. Отпуска и отпускные
    vacation_segments_by_leave: dict[str, list[VacationSegment]] = {}
    vacation_events: list[TimelineEvent] = []

    for leave in input.leaves:
        if leave.kind != "annual_paid":
            continue

        segments = calc_vacation_pay_for_leave(
            leave=leave,
            calendar=calendar,
            average_months=input.average_months,
            salary_periods=input.salary_periods,
        )
        vacation_segments_by_leave[leave.id] = segments

        event = calc_vacation_payment_event(
            leave=leave,
            segments=segments,
            calendar=calendar,
            settings=input.payroll_settings,
        )
        vacation_events.append(event)

    # 4. Премии — агрегируем по месяцам начисления
    bonuses_by_month: dict[YearMonth, Money] = defaultdict(lambda: Money("0.00"))
    for bonus in input.bonuses:
        if not bonus.include_in_average:
            # Для среднего уже неважно; здесь только "когда платим"
            pass
        # Для графика выплат нас интересует месяц / дата фактической выплаты
        if bonus.payout_rule == "with_final":
            # привяжем к final‑дате месяца period_end
            ym = bonus.period_end
            bonuses_by_month[ym] += bonus.amount
        elif bonus.payout_rule == "fixed_date":
            # отдельное событие (ниже)
            pass

    # 5. События зарплаты (аванс + окончательный расчёт)
    payroll_events: list[TimelineEvent] = []

    for ym in year_months:
        stats = month_stats_by_ym[ym]
        bonuses_for_month = bonuses_by_month.get(ym, Money("0.00"))

        if input.payroll_settings.advance_mode == "percent":
            advance_amount, final_amount = split_month_wage_percent(
                month_stats=stats,
                bonuses_for_month=bonuses_for_month,
                settings=input.payroll_settings,
            )
        else:
            advance_amount, final_amount = split_month_wage_proportional(
                profile=input.profile,
                calendar=calendar,
                leaves=input.leaves,
                month_stats=stats,
                bonuses_for_month=bonuses_for_month,
                settings=input.payroll_settings,
            )

        # Аванс
        raw_adv_date = date(ym.year, ym.month, input.payroll_settings.advance_day)
        adv_date = normalize_payday(raw_adv_date, calendar, input.payroll_settings.payday_shift_mode)

        payroll_events.append(
            TimelineEvent(
                date=adv_date,
                amount_gross=advance_amount,
                components=["salary_advance"],
                month_related=ym,
            )
        )

        # Окончательный расчёт в следующем месяце
        next_ym = next_month(ym)
        raw_final_date = date(next_ym.year, next_ym.month, input.payroll_settings.final_day)
        final_date = normalize_payday(raw_final_date, calendar, input.payroll_settings.payday_shift_mode)

        payroll_events.append(
            TimelineEvent(
                date=final_date,
                amount_gross=final_amount,
                components=["salary_final", "bonus"],
                month_related=ym,
            )
        )

    # 6. Разовые премии с фиксированной датой
    fixed_bonus_events: list[TimelineEvent] = []
    for bonus in input.bonuses:
        if bonus.payout_rule == "fixed_date" and bonus.payout_date:
            d = normalize_payday(bonus.payout_date, calendar, input.payroll_settings.payday_shift_mode)
            fixed_bonus_events.append(
                TimelineEvent(
                    date=d,
                    amount_gross=bonus.amount,
                    components=["bonus"],
                    month_related=bonus.period_end,
                    meta={"bonus_id": bonus.id},
                )
            )

    # 7. Объединяем и сортируем события
    events = payroll_events + vacation_events + fixed_bonus_events
    events = [e for e in events if input.start_date <= e.date <= input.end_date]
    events.sort(key=lambda e: e.date)

    # 8. Расчёт НДФЛ и сумм "на руки"
    if input.profile.tax_mode == "none":
        for e in events:
            e.meta["amount_net"] = e.amount_gross
        return events
    else:
        # НДФЛ по прогрессивной шкале 2025+
        return apply_ndfl_to_events(events, input.profile)
```

---

## 7. Экспорт и интеграция

### 7.1. Формат вывода для UI и экспорта

`calculate_timeline` возвращает список `TimelineEvent`. Для экспорта в CSV/Excel и визуализации в UI, события могут быть представлены как словари:

```python
{
    "date": "2026-03-25",
    "amount_gross": "75432.15",
    "amount_net": "65625.77",        # опционально
    "components": "salary_advance;bonus",
    "month_related": "2026-03",
    "meta": {
        "leave_id": "leave-1",
        "bonus_id": "bonus-42"
    }
}
```

Для CSV:

- `date` — ISO‑строка;
- `amount_gross`, `amount_net` — строка с точкой;
- `components` — строка с разделителем `;`;
- `month_related` — `"YYYY-MM"`.

UI (Reflex) сможет:

- строить календарь приходов по `date` и `amount_gross/net`;
- детализировать платеж по `components` и `meta`;
- группировать суммы по месяцам (сумма всех событий внутри месяца).

### 7.2. Валидация и предупреждения

В рамках расчётов ядро может формировать предупреждения (на будущее — отдельный объект, пока можно добавлять в `meta` или возвращать рядом):

- если `final_day > 15` (потенциальное нарушение ТК РФ);
- если нет данных по среднему заработку (используем fallback к окладу);
- если в месяце есть отпуск и итоговый доход сильно ниже «без отпуска» (предупреждение о «невыгодности»);
- если средний заработок за полный месяц (по ПП 540) ниже МРОТ * FTE.

---

## 8. TODO / расширения

- Поддержка сменных графиков (2/2, 3/3 и т.п.) — потребует расширения модели календаря и норм времени.
- Детализированный учёт налогов (прогрессивная шкала, вычеты, соцвычеты).
- Моделирование больничных (расчёт по 2‑летнему периоду).
- Несколько сценариев в одном профиле (например, «факт» и «план с повышением оклада с даты Х»).
- Локализация (поддержка англоязычной версии UI; ядро остаётся на тех же данных).

---

## 9. Итог

Данный `spec.md` фиксирует:

- входные данные (профиль, история начислений, отпуска, премии, настройки выплат);
- структуру внутренних сущностей (статистика по месяцам, сегменты отпуска, события таймлайна);
- алгоритмы:
  - расчёт нормы времени и базового заработка;
  - расчёт среднего дневного заработка и отпускных;
  - разнесение начислений по датам выплат (аванс, окончательная, премии);
  - формирование итогового timeline.

Следующий документ опишет:

- архитектуру Reflex‑приложения (страницы, стейт‑менеджмент, API‑слой);
- формат хранения данных на клиенте/сервере;
- UX‑сценарии (ввод данных, визуализация, экспорт). 
