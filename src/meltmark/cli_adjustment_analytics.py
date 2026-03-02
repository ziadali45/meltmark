"""Adjustment analytics commands: item profiles and the
shrinkage report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import adjustment_analytics
from meltmark.cli_common import Group, ok

group = Group("adjustments", "inventory adjustment analytics")


def _items(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"items": adjustment_analytics.item_profiles(s)})


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = adjustment_analytics.report(s)
    return payload, 1 if payload["repeat_items"] else 0


group.add("items", "adjustment profile per item", action=_items)
group.add("report", "net shrinkage, gross churn, repeat items", action=_report)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the adjustments command group."""
    return group.register(sub)
