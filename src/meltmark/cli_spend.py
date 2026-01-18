"""Spend commands: supplier profiles and the concentration
report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import spend
from meltmark.cli_common import Group, ok

group = Group("spend", "purchasing spend analytics")

group.add(
    "suppliers",
    "spend profile per supplier",
    action=lambda s, c, a: ok({"suppliers": spend.supplier_profiles(s)}),
)
group.add(
    "kinds",
    "ordered spend per material kind",
    action=lambda s, c, a: ok({"kinds": spend.kind_profiles(s)}),
)
group.reporting(
    "report",
    "spend totals, concentration and unfilled orders",
    spend.report,
    "largely_unfilled_orders",
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the spend command group."""
    return group.register(sub)
