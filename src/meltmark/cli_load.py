"""Load-profile commands: metered demand, coincident peak
and demand-charge exposure."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import load_profile
from meltmark.cli_common import Group, ok

group = Group("load", "electricity load profile")


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[dict[str, Any], int]:
    payload = load_profile.report(s, a.demand_cents_per_kw)
    return payload, 1 if payload["backwards_readings"] else 0


group.add(
    "report",
    "metered assets, coincident peak, demand charge exposure",
    ("--demand-cents-per-kw", {"type": int, "default": 1200}),
    action=_report,
)
group.add(
    "assets",
    "one load profile per metered asset, peak first",
    action=lambda s, c, a: ok({"assets": load_profile.asset_profiles(s)}),
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the load-profile command group."""
    return group.register(sub)
