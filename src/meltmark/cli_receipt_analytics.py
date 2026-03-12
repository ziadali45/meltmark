"""Receipt analytics commands: supplier coverage and the
uncertified-receipt report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import receipt_analytics
from meltmark.cli_common import Group, ok

group = Group("receipt-analytics", "goods receipt analytics")


def _suppliers(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"suppliers": receipt_analytics.supplier_profiles(s)})


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = receipt_analytics.report(s)
    return payload, 1 if payload["uncertified"] else 0


group.add("suppliers", "receipt mass and coverage per supplier", action=_suppliers)
group.add("report", "uncertified receipts named with mass", action=_report)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the receipt-analytics command group."""
    return group.register(sub)
