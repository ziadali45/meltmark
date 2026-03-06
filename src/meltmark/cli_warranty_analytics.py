"""Warranty analytics commands: customer profiles and the
confirmation report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import warranty_analytics
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import Group, ok

group = Group("warranty-analytics", "warranty claim analytics")


def _customers(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"customers": warranty_analytics.customer_profiles(s)})


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = warranty_analytics.report(s, as_of=a.as_of or None)
    return payload, 1 if payload["open"] else 0


group.add("customers", "claim profile per customer", action=_customers)
group.add(
    "report",
    "open claims, confirmation rate, cost per unit",
    ("--as-of", _EMPTY),
    action=_report,
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the warranty-analytics command group."""
    return group.register(sub)
