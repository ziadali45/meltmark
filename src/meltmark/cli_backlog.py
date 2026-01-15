"""Maintenance backlog commands: asset profiles and the
ageing report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import backlog
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import Group, ok

group = Group("backlog", "maintenance backlog analytics")


def _assets(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"assets": backlog.asset_profiles(s, as_of=a.as_of or None)})


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = backlog.report(s, as_of=a.as_of or None)
    return payload, 1 if payload["overdue_codes"] else 0


group.add("assets", "open backlog per asset", ("--as-of", _EMPTY), action=_assets)
group.add(
    "report",
    "open and overdue work, ageing bands and throughput",
    ("--as-of", _EMPTY),
    action=_report,
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the backlog command group."""
    return group.register(sub)
