"""Reliability commands: fleet failure analytics and the
downtime Pareto."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import reliability
from meltmark.cli_common import Group, ok

group = Group("reliability", "reliability analytics")

group.reporting(
    "report",
    "asset profiles, repeat offenders, wear-out assets",
    reliability.report,
    "repeat_offenders",
    "wear_out_assets",
)
group.add(
    "assets",
    "one reliability profile per asset with breakdowns",
    action=lambda s, c, a: ok({"assets": reliability.asset_profiles(s)}),
)
group.add(
    "pareto",
    "downtime minutes by category with cumulative share",
    action=lambda s, c, a: ok({"downtime_pareto": reliability.downtime_pareto(s)}),
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the reliability command group."""
    return group.register(sub)
