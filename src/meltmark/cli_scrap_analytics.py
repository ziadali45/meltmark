"""Scrap analytics commands: reason, step and lot profiles
plus the concentration report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import scrap_analytics
from meltmark.cli_common import Group, ok

group = Group("scrap-analytics", "scrap loss analytics")


def _reasons(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"reasons": scrap_analytics.reason_profiles(s)})


def _steps(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"steps": scrap_analytics.step_profiles(s)})


def _lots(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"lots": scrap_analytics.lot_profiles(s, limit=a.limit)})


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = scrap_analytics.report(s)
    return payload, 1 if payload["lot_specific"] else 0


group.add("reasons", "scrap quantity per reason code", action=_reasons)
group.add("steps", "scrap quantity per step", action=_steps)
group.add(
    "lots",
    "lots carrying the most scrap",
    ("--limit", {"type": int, "default": 20}),
    action=_lots,
)
group.add("report", "scrap concentration report", action=_report)

register = group.register
