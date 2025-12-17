"""Demand-signal commands: monthly intake, forecast
backtest, seasonality and part pattern classes."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import demand_signal
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import Group, ok

group = Group("demand", "demand signal and forecast quality")


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[dict[str, Any], int]:
    payload = demand_signal.report(s, a.alpha_bp)
    return payload, 1 if payload["erratic_parts"] else 0


group.add(
    "report",
    "intake series, forecast backtest, seasonality, XYZ census",
    ("--alpha-bp", {"type": int, "default": 3000}),
    action=_report,
)
group.add(
    "series",
    "monthly ordered quantity, zero-filled",
    ("--part", _EMPTY),
    action=lambda s, c, a: ok({"series": demand_signal.monthly_series(s, a.part or None)}),
)
group.add(
    "parts",
    "part pattern classes with next-month forecasts",
    action=lambda s, c, a: ok({"parts": demand_signal.part_profiles(s)}),
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the demand command group."""
    return group.register(sub)
