"""PayTimeline Reflex UI package."""

from __future__ import annotations

from typing import TYPE_CHECKING

__all__ = ["PayTimelineState"]

if TYPE_CHECKING:
    from .state import PayTimelineState


def __getattr__(name: str):  # pragma: no cover - simple lazy import
    if name == "PayTimelineState":
        from .state import PayTimelineState

        return PayTimelineState
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
