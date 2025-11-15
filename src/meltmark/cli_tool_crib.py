"""Tool-crib commands: items, issues, returns and the overdue
and lost report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, tool_crib
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_COMMANDS: tuple[Command, ...] = (
    (
        "item-create",
        "register a crib item at its home location",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--kind", {"choices": specs.CRIB_ITEM_KINDS, "default": "hand_tool"}),
        ("--location", _EMPTY),
        ("--replacement-cents", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "item-list",
        "list crib items with open issues",
        ("--kind", {"choices": specs.CRIB_ITEM_KINDS}),
        ("--status", {"choices": specs.CRIB_ITEM_STATUSES}),
    ),
    ("item-show", "show one item with its issue history", "code"),
    (
        "item-status",
        "move an item to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.CRIB_ITEM_STATUSES}),
    ),
    (
        "issue",
        "issue one available item to a person or job",
        ("--code", _REQ),
        ("--item", _REQ),
        ("--to", _REQ),
        ("--job", _EMPTY),
        ("--issued-on", _EMPTY),
        ("--due-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "return",
        "return an issued item; exit 1 on damaged or lost",
        "code",
        ("--condition", {"choices": specs.CRIB_CONDITIONS, "default": "good"}),
        ("--returned-on", _EMPTY),
    ),
    ("report", "issued, overdue, repair and lost items", ("--as-of", _EMPTY)),
)


def _return(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    item = tool_crib.return_item(
        s, c.actor, a.code, condition=a.condition, returned_on=a.returned_on or None
    )
    return item, 1 if a.condition in ("damaged", "lost") else 0


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = tool_crib.report(s, a.as_of or None)
    bad = report["overdue"] or report["lost"] or report["in_repair"]
    return report, 1 if bad else 0


_ACTIONS: Actions = {
    "item-create": lambda s, c, a: ok(
        tool_crib.create_item(
            s,
            c.actor,
            a.code,
            a.name,
            kind=a.kind,
            location=a.location,
            replacement_cents=a.replacement_cents,
            notes=a.notes,
        )
    ),
    "item-list": lambda s, c, a: ok({"items": tool_crib.list_items(s, a.kind, a.status)}),
    "item-show": lambda s, c, a: ok(tool_crib.get_item(s, a.code)),
    "item-status": lambda s, c, a: ok(tool_crib.set_item_status(s, c.actor, a.code, a.status)),
    "issue": lambda s, c, a: ok(
        tool_crib.issue_item(
            s,
            c.actor,
            a.code,
            a.item,
            a.to,
            job_ref=a.job,
            issued_on=a.issued_on or None,
            due_on=a.due_on or None,
            notes=a.notes,
        )
    ),
    "return": _return,
    "report": _report,
}


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the tool-crib command group."""
    return group_register(
        "tool-crib", "shared tool crib", "tool_crib_command", _COMMANDS, _ACTIONS
    )(sub)
