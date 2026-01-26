from __future__ import annotations

from decimal import Decimal

from .utils import Money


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
