"""Shipment analytics commands: customer packing share,
carrier gross weight, in-transit shipments, and the
dispatch report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import shipment_analytics
from meltmark.cli_common import Group, ok

group = Group("shipment-analytics", "shipment and packing analytics")


def _customers(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"customers": shipment_analytics.customer_profiles(s)})


def _carriers(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    return ok({"carriers": shipment_analytics.carrier_profiles(s)})


def _transit(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    rows = shipment_analytics.in_transit(s, as_of=a.as_of)
    return {"in_transit": rows}, 1 if rows else 0


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = shipment_analytics.report(s, as_of=a.as_of)
    return payload, 1 if payload["in_transit"] else 0


group.add("customers", "packing share per customer", action=_customers)
group.add("carriers", "gross weight per carrier", action=_carriers)
group.add("transit", "dispatched but undelivered shipments", "--as-of", action=_transit)
group.add("report", "dispatch and packing report", "--as-of", action=_report)

register = group.register
