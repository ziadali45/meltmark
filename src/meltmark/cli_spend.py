"""Spend commands: supplier profiles and the concentration
report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import spend
from meltmark.cli_common import Group

group = Group("spend", "purchasing spend analytics")

group.listing("suppliers", "spend profile per supplier", "suppliers", spend.supplier_profiles)
group.listing("kinds", "ordered spend per material kind", "kinds", spend.kind_profiles)
group.reporting(
    "report",
    "spend totals, concentration and unfilled orders",
    spend.report,
    "largely_unfilled_orders",
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the spend command group."""
    return group.register(sub)
