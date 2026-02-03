from __future__ import annotations

from decimal import Decimal

from .models import EmployeeProfile, TimelineEvent
from .utils import Money

TAXABLE_COMPONENTS = {"salary_advance", "salary_final", "vacation", "bonus"}


def calc_ndfl_total_for_base(base: Money) -> Money:
    b = base
    t1 = Decimal("2400000")
    t2 = Decimal("5000000")
    t3 = Decimal("20000000")
    t4 = Decimal("50000000")

    if b <= t1:
        return b * Decimal("0.13")
    if b <= t2:
        return (b - t1) * Decimal("0.15") + Decimal("312000")
    if b <= t3:
        return (b - t2) * Decimal("0.18") + Decimal("702000")
    if b <= t4:
        return (b - t3) * Decimal("0.20") + Decimal("3402000")
    return (b - t4) * Decimal("0.22") + Decimal("9402000")


def invert_net_to_gross_yearly(net_year: Money) -> Money:
    """Estimate gross annual income for a desired net income using binary search."""
    if net_year <= 0:
        return Money("0.00")

    low = net_year
    high = net_year
    while high - calc_ndfl_total_for_base(high) < net_year:
        high *= Decimal("2")

    for _ in range(80):
        mid = (low + high) / Decimal("2")
        mid_net = mid - calc_ndfl_total_for_base(mid)
        if mid_net < net_year:
            low = mid
        else:
            high = mid

    return high.quantize(Decimal("0.01"))


def invert_net_to_gross_monthly(net_month: Money) -> Money:
    """Convert a stable monthly net amount to gross using annual inversion."""
    gross_year = invert_net_to_gross_yearly(net_month * Decimal("12"))
    return (gross_year / Decimal("12")).quantize(Decimal("0.01"))


def is_taxable_event(event: TimelineEvent) -> bool:
    return any(component in TAXABLE_COMPONENTS for component in event.components)


def apply_ndfl_to_events(
    events: list[TimelineEvent],
    profile: EmployeeProfile,
) -> list[TimelineEvent]:
    events_sorted = sorted(events, key=lambda e: e.date)

    current_year: int | None = None
    cumulative_base = Money("0.00")
    cumulative_tax = Money("0.00")

    for event in events_sorted:
        year = event.date.year
        if year != current_year:
            current_year = year
            cumulative_base = Money("0.00")
            cumulative_tax = Money("0.00")

        if is_taxable_event(event):
            base_after = cumulative_base + event.amount_gross
            total_tax_after = calc_ndfl_total_for_base(base_after)
            tax_for_event = total_tax_after - cumulative_tax

            cumulative_base = base_after
            cumulative_tax = total_tax_after

            event.meta["tax_withheld"] = tax_for_event
            event.meta["amount_net"] = event.amount_gross - tax_for_event
        else:
            event.meta["tax_withheld"] = Money("0.00")
            event.meta["amount_net"] = event.amount_gross

    return events_sorted
