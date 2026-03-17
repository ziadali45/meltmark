"""Payment analytics commands: method mix and the
unallocated-cash report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import payment_analytics
from meltmark.cli_common import Group, ok

group = Group("payment-analytics", "payment analytics")


def _methods(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"methods": payment_analytics.method_profiles(s)})


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = payment_analytics.report(s)
    return payload, 1 if payload["unallocated"] else 0


group.add("methods", "payment value per method", action=_methods)
group.add("report", "unallocated cash named per payment", action=_report)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the payment-analytics command group."""
    return group.register(sub)
