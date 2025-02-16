"""Lifting equipment commands: register, inspect, retire, report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import lifting, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "register lifting equipment",
        ("--code", _REQ),
        ("--kind", {"required": True, "choices": specs.LIFTING_KINDS}),
        ("--rated-kg", {"type": int, "required": True}),
        ("--description", _EMPTY),
        ("--interval-days", {"type": int, "default": 180}),
        ("--next-due-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list lifting equipment",
        ("--kind", {"choices": specs.LIFTING_KINDS}),
        ("--status", {"choices": specs.LIFTING_STATUSES}),
        ("--as-of", _EMPTY),
        ("--overdue-only", {"action": "store_true"}),
    ),
    ("show", "show equipment with inspections", "code", "--as-of"),
    (
        "inspect",
        "record a thorough examination",
        ("--code", _REQ),
        ("--equipment", _REQ),
        ("--inspector", _REQ),
        ("--result", {"required": True, "choices": specs.LIFTING_RESULTS}),
        ("--inspected-on", _EMPTY),
        ("--defects", _EMPTY),
    ),
    ("retire", "retire equipment permanently", "code", ("--reason", _REQ)),
    ("report", "lifting register report", ("--as-of", _REQ)),
)


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        lifting.create_equipment(
            s,
            c.actor,
            a.code,
            a.kind,
            a.rated_kg,
            description=a.description,
            interval_days=a.interval_days,
            next_due_on=a.next_due_on or None,
            notes=a.notes,
        )
    )


def _inspect(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = lifting.record_inspection(
        s,
        c.actor,
        a.code,
        a.equipment,
        a.inspector,
        a.result,
        inspected_on=a.inspected_on or None,
        defects=a.defects,
    )
    return result, 1 if result["status"] == "quarantined" else 0


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = lifting.lifting_report(s, a.as_of)
    return report, 1 if report["overdue"] or report["quarantined"] else 0


_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok(
        {"equipment": lifting.list_equipment(s, a.kind, a.status, a.as_of or None, a.overdue_only)}
    ),
    "show": lambda s, c, a: ok(lifting.get_equipment(s, a.code, a.as_of)),
    "inspect": _inspect,
    "retire": lambda s, c, a: ok(lifting.retire_equipment(s, c.actor, a.code, a.reason)),
    "report": _report,
}

register = group_register(
    "lifting", "lifting equipment register", "lifting_command", _COMMANDS, _ACTIONS
)
