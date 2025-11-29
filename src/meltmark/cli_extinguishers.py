"""Fire-extinguisher commands: units, monthly checks,
services and the overdue report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import extinguishers, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import (
    Actions,
    Command,
    group_register,
    list_action,
    ok,
    report_action,
    show_action,
    status_action,
)

_COMMANDS: tuple[Command, ...] = (
    (
        "unit-create",
        "register an extinguisher at its location",
        ("--code", _REQ),
        ("--location", _REQ),
        ("--kind", {"required": True, "choices": specs.EXTINGUISHER_KINDS}),
        ("--nominal-weight-g", _REQ_INT),
        ("--manufactured-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "unit-list",
        "list extinguishers with latest verdict and due dates",
        ("--status", {"choices": specs.EXTINGUISHER_STATUSES}),
    ),
    ("unit-show", "show one extinguisher with checks and services", "code"),
    (
        "unit-status",
        "move an extinguisher to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.EXTINGUISHER_STATUSES}),
    ),
    (
        "check-record",
        "record a monthly visual check",
        ("--code", _REQ),
        ("--extinguisher", _REQ),
        ("--weight-g", _REQ_INT),
        ("--pressure-failed", {"action": "store_true"}),
        ("--pin-broken", {"action": "store_true"}),
        ("--checked-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "service-record",
        "record annual service, pressure test, refill or repair",
        ("--code", _REQ),
        ("--extinguisher", _REQ),
        ("--service-kind", {"required": True, "choices": specs.EXTINGUISHER_SERVICES}),
        ("--cost-cents", {"type": int, "default": 0}),
        ("--serviced-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "overdue checks and services, failed units, coverage"),
)

_ACTIONS: Actions = {
    "unit-create": lambda s, c, a: ok(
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
    "unit-list": list_action("extinguishers", extinguishers.list_extinguishers, "status"),
    "unit-show": show_action(extinguishers.get_extinguisher),
    "unit-status": status_action(extinguishers.set_extinguisher_status),
    "check-record": lambda s, c, a: ok(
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
    "service-record": lambda s, c, a: ok(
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
    "report": report_action(
        extinguishers.report, "failed_checks", "check_overdue", "annual_overdue"
    ),
}


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the extinguisher command group."""
    return group_register(
        "extinguishers", "fire extinguishers", "extinguishers_command", _COMMANDS, _ACTIONS
    )(sub)
