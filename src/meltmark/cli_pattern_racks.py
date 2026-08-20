"""Pattern-shop commands: racks, inspections, repairs and loans."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import pattern_racks, specs
from meltmark.cli_common import COST_CENTS_ARG as _COST_CENTS
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_PATTERN_COMMANDS: tuple[Command, ...] = (
    (
        "rack-create",
        "register a pattern storage rack",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--capacity", {"required": True, "type": int}),
        ("--notes", _EMPTY),
    ),
    (
        "rack-list",
        "list pattern racks",
        ("--status", {"choices": specs.RACK_STATUSES}),
        ("--as-of", _EMPTY),
    ),
    ("rack-show", "show a rack with inspections, repairs and loans", "code", ("--as-of", _EMPTY)),
    (
        "rack-status",
        "open, close or retire a rack",
        "code",
        ("--status", {"required": True, "choices": specs.RACK_STATUSES}),
    ),
    (
        "inspect-record",
        "record a pattern condition inspection",
        ("--code", _REQ),
        ("--rack", _REQ),
        ("--pattern", _REQ),
        ("--condition", {"required": True, "choices": specs.PATTERN_CONDITIONS}),
        ("--inspected-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "repair-open",
        "open a pattern repair",
        ("--code", _REQ),
        ("--rack", _REQ),
        ("--pattern", _REQ),
        ("--opened-on", _EMPTY),
        _COST_CENTS,
        ("--notes", _EMPTY),
    ),
    (
        "repair-status",
        "move a pattern repair to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.PATTERN_REPAIR_STATUSES}),
        ("--cost-cents", {"type": int}),
    ),
    (
        "loan-record",
        "loan a pattern to moulding",
        ("--code", _REQ),
        ("--rack", _REQ),
        ("--pattern", _REQ),
        ("--borrower", _REQ),
        ("--due-on", _REQ),
        ("--loaned-on", _EMPTY),
    ),
    ("loan-return", "return a loaned pattern", "code", ("--returned-on", _EMPTY)),
    ("report", "pattern shop report", ("--as-of", _EMPTY)),
)


def _rack_create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(pattern_racks.register_rack(s, c.actor, a.code, a.name, a.capacity, notes=a.notes))


def _inspect_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = pattern_racks.record_inspection(
        s,
        c.actor,
        a.code,
        a.rack,
        a.pattern,
        a.condition,
        inspected_on=a.inspected_on or None,
        notes=a.notes,
    )
    return result, 1 if a.condition == "repair_needed" else 0


def _repair_open(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        pattern_racks.open_repair(
            s,
            c.actor,
            a.code,
            a.rack,
            a.pattern,
            opened_on=a.opened_on or None,
            cost_cents=a.cost_cents,
            notes=a.notes,
        )
    )


def _loan_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        pattern_racks.loan_pattern(
            s,
            c.actor,
            a.code,
            a.rack,
            a.pattern,
            a.borrower,
            a.due_on,
            loaned_on=a.loaned_on or None,
        )
    )


_PATTERN_ACTIONS: Actions = {
    "rack-create": _rack_create,
    "rack-list": lambda s, c, a: ok({"racks": pattern_racks.racks(s, a.status, a.as_of or None)}),
    "rack-show": lambda s, c, a: ok(pattern_racks.rack(s, a.code, a.as_of or None)),
    "rack-status": lambda s, c, a: ok(pattern_racks.set_rack_status(s, c.actor, a.code, a.status)),
    "inspect-record": _inspect_record,
    "repair-open": _repair_open,
    "repair-status": lambda s, c, a: ok(
        pattern_racks.set_repair_status(s, c.actor, a.code, a.status, a.cost_cents)
    ),
    "loan-record": _loan_record,
    "loan-return": lambda s, c, a: ok(
        pattern_racks.return_pattern(s, c.actor, a.code, a.returned_on or None)
    ),
    "report": lambda s, c, a: ok(pattern_racks.pattern_shop_report(s, a.as_of or None)),
}

register = group_register(
    "pattern-shop",
    "pattern shop racks",
    "pattern_shop_command",
    _PATTERN_COMMANDS,
    _PATTERN_ACTIONS,
)
