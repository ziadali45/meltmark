"""Dispatch-yard commands: loading bays, vehicle loadings
judged on weight and restraint, bay checks and the report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import dispatch, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_DISPATCH_COMMANDS: tuple[Command, ...] = (
    (
        "bay-create",
        "register a dispatch loading bay",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--weight-limit-kg", {"required": True, "type": int}),
        ("--notes", _EMPTY),
    ),
    (
        "bay-list",
        "list dispatch bays",
        ("--status", {"choices": specs.BAY_STATUSES}),
    ),
    ("bay-show", "show a bay with loadings and checks", "code"),
    (
        "bay-status",
        "open, close, maintain or retire a bay",
        "code",
        ("--status", {"required": True, "choices": specs.BAY_STATUSES}),
    ),
    (
        "loading-record",
        "record a vehicle loading",
        ("--code", _REQ),
        ("--bay", _REQ),
        ("--vehicle", _REQ),
        ("--weight-kg", {"required": True, "type": int}),
        ("--restraint", {"required": True, "choices": specs.RESTRAINT_RESULTS}),
        ("--quantity", {"type": int, "default": 0}),
        ("--loaded-on", _EMPTY),
    ),
    (
        "check-record",
        "record a bay safety check",
        ("--code", _REQ),
        ("--bay", _REQ),
        ("--result", {"required": True, "choices": specs.RESTRAINT_RESULTS}),
        ("--checked-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "dispatch yard report"),
)


def _bay_create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(dispatch.register_bay(s, c.actor, a.code, a.name, a.weight_limit_kg, notes=a.notes))


def _loading_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = dispatch.record_loading(
        s,
        c.actor,
        a.code,
        a.bay,
        a.vehicle,
        a.weight_kg,
        a.restraint,
        quantity=a.quantity,
        loaded_on=a.loaded_on or None,
    )
    return result, 1 if result["recorded_loading"]["verdict"] == "action_required" else 0


def _check_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = dispatch.record_bay_check(
        s,
        c.actor,
        a.code,
        a.bay,
        a.result,
        checked_on=a.checked_on or None,
        notes=a.notes,
    )
    return result, 1 if a.result == "fail" else 0


_DISPATCH_ACTIONS: Actions = {
    "bay-create": _bay_create,
    "bay-list": lambda s, c, a: ok({"bays": dispatch.bays(s, a.status)}),
    "bay-show": lambda s, c, a: ok(dispatch.bay(s, a.code)),
    "bay-status": lambda s, c, a: ok(dispatch.set_bay_status(s, c.actor, a.code, a.status)),
    "loading-record": _loading_record,
    "check-record": _check_record,
    "report": lambda s, c, a: ok(dispatch.dispatch_report(s)),
}

register = group_register(
    "dispatch", "dispatch yard", "dispatch_command", _DISPATCH_COMMANDS, _DISPATCH_ACTIONS
)
