from __future__ import annotations

from decimal import Decimal


def format_money(value: float | Decimal) -> str:
    """Format money with spaces and two decimals."""
    return f"{float(value):,.2f}".replace(",", " ")
