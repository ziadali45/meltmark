"""Complaint response commands: customer profiles and the
ageing report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import complaint_analytics
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import Group, ok

group = Group("complaint-response", "complaint response analytics")


def _customers(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"customers": complaint_analytics.customer_profiles(s, as_of=a.as_of or None)})


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = complaint_analytics.report(s, as_of=a.as_of or None)
    return payload, 1 if payload["overdue_codes"] else 0


group.add("customers", "complaint profile per customer", ("--as-of", _EMPTY), action=_customers)
group.add(
    "report",
    "open and overdue complaints, closure speed",
    ("--as-of", _EMPTY),
    action=_report,
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the complaint-response command group."""
    return group.register(sub)
