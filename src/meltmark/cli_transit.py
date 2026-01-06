"""Transit commands: carrier and customer profiles and the
overdue-load report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import transit
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import Group, ok

group = Group("transit", "shipment transit analytics")

group.add(
    "carriers",
    "transit profile per carrier",
    action=lambda s, c, a: ok({"carriers": transit.carrier_profiles(s)}),
)
group.add(
    "customers",
    "transit profile per customer",
    action=lambda s, c, a: ok({"customers": transit.customer_profiles(s)}),
)


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = transit.report(s, as_of=a.as_of or None)
    return payload, 1 if payload["overdue_codes"] else 0


group.add(
    "report",
    "transit volumes, percentiles and overdue loads",
    ("--as-of", _EMPTY),
    action=_report,
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the transit command group."""
    return group.register(sub)
