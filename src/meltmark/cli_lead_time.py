"""Lead-time commands: supplier delivery performance and
the safety stock variability implies."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import lead_time
from meltmark.cli_common import Group, ok

group = Group("lead-time", "supplier lead-time analytics")


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[dict[str, Any], int]:
    payload = lead_time.report(s, a.daily_demand_g)
    return payload, 1 if payload["late_orders"] else 0


group.add(
    "report",
    "lead-time census with late and incomplete orders named",
    ("--daily-demand-g", {"type": int, "default": 0}),
    action=_report,
)
group.add(
    "suppliers",
    "one lead-time profile per supplier, slowest first",
    ("--daily-demand-g", {"type": int, "default": 0}),
    action=lambda s, c, a: ok({"suppliers": lead_time.supplier_profiles(s, a.daily_demand_g)}),
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the lead-time command group."""
    return group.register(sub)
