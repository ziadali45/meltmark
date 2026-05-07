"""Reliability commands: fleet failure analytics and the
downtime Pareto."""

from __future__ import annotations

from meltmark import reliability
from meltmark.cli_common import Group

group = Group("reliability", "reliability analytics")

group.reporting(
    "report",
    "asset profiles, repeat offenders, wear-out assets",
    reliability.report,
    "repeat_offenders",
    "wear_out_assets",
)
group.listing(
    "assets",
    "one reliability profile per asset with breakdowns",
    "assets",
    reliability.asset_profiles,
)
group.listing(
    "pareto",
    "downtime minutes by category with cumulative share",
    "downtime_pareto",
    reliability.downtime_pareto,
)

register = group.register
