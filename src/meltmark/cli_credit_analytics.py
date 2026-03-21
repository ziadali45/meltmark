"""Credit analytics commands: reason profiles and the
unreferenced-note report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import credit_analytics
from meltmark.cli_common import Group, ok

group = Group("credit-analytics", "credit note analytics")


def _reasons(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"reasons": credit_analytics.reason_profiles(s)})


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = credit_analytics.report(s)
    return payload, 1 if payload["unreferenced"] else 0


group.add("reasons", "credit value per reason", action=_reasons)
group.add("report", "unreferenced credit notes named", action=_report)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the credit-analytics command group."""
    return group.register(sub)
