"""Return analytics commands: reason profiles and the
short-receipt report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import return_analytics
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import Group, ok

group = Group("return-analytics", "customer return analytics")


def _reasons(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"reasons": return_analytics.reason_profiles(s)})


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = return_analytics.report(s, as_of=a.as_of or None)
    return payload, 1 if payload["short_receipts"] else 0


group.add("reasons", "return volume by reason code", action=_reasons)
group.add(
    "report",
    "short receipts and pending dispositions",
    ("--as-of", _EMPTY),
    action=_report,
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the return-analytics command group."""
    return group.register(sub)
