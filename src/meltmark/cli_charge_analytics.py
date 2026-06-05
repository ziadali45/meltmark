"""Charge analytics commands: material-kind mix, per-heat
charge cost, and the returns-share report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import charge_analytics
from meltmark.cli_common import Group, ok

group = Group("charge-analytics", "furnace charge analytics")


def _kinds(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"kinds": charge_analytics.kind_profiles(s)})


def _heats(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"heats": charge_analytics.heat_profiles(s)})


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = charge_analytics.report(s)
    return payload, 1 if payload["heats_without_returns"] else 0


group.add("kinds", "charge mass and cost per material kind", action=_kinds)
group.add("heats", "charge cost per heat", action=_heats)
group.add("report", "charge mix and returns share", action=_report)

register = group.register
