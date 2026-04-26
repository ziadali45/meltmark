"""Fire-extinguisher commands: units, monthly checks,
services and the overdue report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import extinguishers, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group

group = Group("extinguishers", "fire extinguishers")

group.calling(
    "unit-create",
    "register an extinguisher at its location",
    extinguishers.create_extinguisher,
    ("--code", _REQ),
    ("--location", _REQ),
    ("--kind", {"required": True, "choices": specs.EXTINGUISHER_KINDS}),
    ("--nominal-weight-g", _REQ_INT),
    ("--manufactured-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "location", "kind", "nominal_weight_g"),
    kwargs=("notes",),
    optional=("manufactured_on",),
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
group.calling(
    "check-record",
    "record a monthly visual check",
    extinguishers.record_check,
    ("--code", _REQ),
    ("--extinguisher", _REQ),
    ("--weight-g", _REQ_INT),
    ("--pressure-failed", {"action": "store_true"}),
    ("--pin-broken", {"action": "store_true"}),
    ("--checked-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "extinguisher", "weight_g"),
    kwargs=("notes",),
    optional=("checked_on",),
    negated={"pressure_failed": "pressure_ok", "pin_broken": "pin_sealed"},
)
group.calling(
    "service-record",
    "record annual service, pressure test, refill or repair",
    extinguishers.record_service,
    ("--code", _REQ),
    ("--extinguisher", _REQ),
    ("--service-kind", {"required": True, "choices": specs.EXTINGUISHER_SERVICES}),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--serviced-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "extinguisher", "service_kind"),
    kwargs=("cost_cents", "notes"),
    optional=("serviced_on",),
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
