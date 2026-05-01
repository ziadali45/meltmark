"""Win/loss commands: customer profiles and the decided
quote report."""

from __future__ import annotations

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

register = group.register
