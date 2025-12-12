"""Fire-extinguisher commands: units, monthly checks,
services and the overdue report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import extinguishers, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("extinguishers", "fire extinguishers")

group.add(
    "unit-create",
    "register an extinguisher at its location",
    ("--code", _REQ),
    ("--location", _REQ),
    ("--kind", {"required": True, "choices": specs.EXTINGUISHER_KINDS}),
    ("--nominal-weight-g", _REQ_INT),
    ("--manufactured-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        extinguishers.create_extinguisher(
            s,
            c.actor,
            a.code,
            a.location,
            a.kind,
            a.nominal_weight_g,
            manufactured_on=a.manufactured_on or None,
            notes=a.notes,
        )
    ),
)
group.listing(
    "unit-list",
    "list extinguishers with latest verdict and due dates",
    "extinguishers",
    extinguishers.list_extinguishers,
    ("--status", {"choices": specs.EXTINGUISHER_STATUSES}),
    filters=("status",),
)
group.showing(
    "unit-show",
    "show one extinguisher with checks and services",
    extinguishers.get_extinguisher,
)
group.status(
    "unit-status",
    "move an extinguisher to a new status",
    extinguishers.set_extinguisher_status,
    specs.EXTINGUISHER_STATUSES,
)
group.add(
    "check-record",
    "record a monthly visual check",
    ("--code", _REQ),
    ("--extinguisher", _REQ),
    ("--weight-g", _REQ_INT),
    ("--pressure-failed", {"action": "store_true"}),
    ("--pin-broken", {"action": "store_true"}),
    ("--checked-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        extinguishers.record_check(
            s,
            c.actor,
            a.code,
            a.extinguisher,
            a.weight_g,
            pressure_ok=not a.pressure_failed,
            pin_sealed=not a.pin_broken,
            checked_on=a.checked_on or None,
            notes=a.notes,
        )
    ),
)
group.add(
    "service-record",
    "record annual service, pressure test, refill or repair",
    ("--code", _REQ),
    ("--extinguisher", _REQ),
    ("--service-kind", {"required": True, "choices": specs.EXTINGUISHER_SERVICES}),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--serviced-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        extinguishers.record_service(
            s,
            c.actor,
            a.code,
            a.extinguisher,
            a.service_kind,
            cost_cents=a.cost_cents,
            serviced_on=a.serviced_on or None,
            notes=a.notes,
        )
    ),
)
group.reporting(
    "report",
    "overdue checks and services, failed units, coverage",
    extinguishers.report,
    "failed_checks",
    "check_overdue",
    "annual_overdue",
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the extinguisher command group."""
    return group.register(sub)
