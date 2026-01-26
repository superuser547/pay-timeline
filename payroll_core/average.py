from __future__ import annotations

from decimal import Decimal

from .models import AverageEarningsMonth, SalaryPeriod
from .utils import Money


def calc_average_daily_earnings(
    average_months: list[AverageEarningsMonth],
    salary_periods: list[SalaryPeriod],
    leave_start_date,
) -> Money:
    """Placeholder average earnings calculation.

    Returns zero while detailed business logic is implemented.
    """
    _ = (average_months, salary_periods, leave_start_date)
    return Money("0.00")


def calc_ndfl_backwards_from_net(net_amount: Money, tax_rate: Decimal) -> Money:
    """Simple inverse calculation for flat tax rate scenarios."""
    if tax_rate >= 1:
        return Money("0.00")
    return net_amount / (Decimal("1") - tax_rate)
