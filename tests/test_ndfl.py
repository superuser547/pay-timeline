from __future__ import annotations

from datetime import date

from payroll_core.models import EmployeeProfile, TimelineEvent
from payroll_core.ndfl import (
    apply_ndfl_to_events,
    calc_ndfl_total_for_base,
    invert_net_to_gross_yearly,
)
from payroll_core.utils import Money


def test_progressive_ndfl_matches_total_base() -> None:
    profile = EmployeeProfile(
        employment_start=date(2024, 1, 1),
        tax_mode="progressive_2025",
    )
    events = [
        TimelineEvent(
            date=date(2024, 1, 15),
            amount_gross=Money("1000000.00"),
            components=["salary_final"],
        ),
        TimelineEvent(
            date=date(2024, 3, 15),
            amount_gross=Money("2000000.00"),
            components=["salary_final"],
        ),
        TimelineEvent(
            date=date(2024, 6, 15),
            amount_gross=Money("3000000.00"),
            components=["salary_final"],
        ),
        TimelineEvent(
            date=date(2024, 11, 15),
            amount_gross=Money("15000000.00"),
            components=["salary_final"],
        ),
    ]

    taxed = apply_ndfl_to_events(events, profile)
    total_base = sum((event.amount_gross for event in taxed), Money("0.00"))
    total_tax = sum((event.meta["tax_withheld"] for event in taxed), Money("0.00"))

    assert total_tax == calc_ndfl_total_for_base(total_base)


def test_invert_net_to_gross_yearly_matches_base() -> None:
    gross_values = [
        Money("1200000.00"),
        Money("3600000.00"),
        Money("12000000.00"),
        Money("60000000.00"),
    ]

    for gross in gross_values:
        net = gross - calc_ndfl_total_for_base(gross)
        inverted = invert_net_to_gross_yearly(net)
        assert abs(inverted - gross) <= Money("0.01")
