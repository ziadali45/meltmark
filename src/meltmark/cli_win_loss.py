"""Win/loss commands: customer profiles and the decided
quote report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import win_loss
from meltmark.cli_common import Group

group = Group("win-loss", "quote win/loss analytics")

group.listing("customers", "win/loss profile per customer", "customers", win_loss.customer_profiles)
group.reporting(
    "report",
    "win rates by lead-time and value band",
    win_loss.report,
    "never_won_customers",
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the win-loss command group."""
    return group.register(sub)
