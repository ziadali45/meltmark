"""Shift-handover commands: open, add items, acknowledge, resolve or
carry items, close, and the unclosed/urgent report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import handover, specs

# Handover severities and areas come from the shared vocabulary.
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "open a shift handover",
        ("--code", _REQ),
        ("--shift-on", _REQ),
        ("--outgoing", _REQ),
        ("--incoming", _REQ),
        ("--outgoing-lead", _EMPTY),
    ),
    (
        "item-add",
        "add an open item",
        ("--code", _REQ),
        ("--handover", _REQ),
        ("--area", {"required": True, "choices": specs.HANDOVER_AREAS}),
        ("--title", _REQ),
        ("--severity", {"choices": specs.HANDOVER_SEVERITIES, "default": "info"}),
        ("--detail", _EMPTY),
    ),
    ("show", "show a handover with items", "code"),
    ("list", "list handovers", "--shift-on", ("--status", {"choices": specs.HANDOVER_STATUSES})),
    ("acknowledge", "incoming lead takes ownership", "code", ("--incoming-lead", _REQ)),
    ("resolve", "resolve an item", "code", ("--resolution", _REQ)),
    ("carry", "carry an item into a later handover", "code", ("--to", _REQ)),
    ("close", "close a settled handover", "code"),
    ("report", "unclosed and urgent handover report", "--as-of"),
)


def _handover_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = handover.handover_report(s, as_of=a.as_of)
    return result, 1 if result["urgent_open_items"] else 0


_ACTIONS: Actions = {
    "create": lambda s, c, a: ok(
        handover.create_handover(
            s,
            c.actor,
            a.code,
            a.shift_on,
            a.outgoing,
            a.incoming,
            outgoing_lead=a.outgoing_lead,
        )
    ),
    "item-add": lambda s, c, a: ok(
        handover.add_item(
            s,
            c.actor,
            a.code,
            a.handover,
            a.area,
            a.title,
            severity=a.severity,
            detail=a.detail,
        )
    ),
    "show": lambda s, c, a: ok(handover.get_handover(s, a.code)),
    "list": lambda s, c, a: ok({"handovers": handover.list_handovers(s, a.status, a.shift_on)}),
    "acknowledge": lambda s, c, a: ok(
        handover.acknowledge_handover(s, c.actor, a.code, a.incoming_lead)
    ),
    "resolve": lambda s, c, a: ok(handover.resolve_item(s, c.actor, a.code, a.resolution)),
    "carry": lambda s, c, a: ok(handover.carry_item(s, c.actor, a.code, a.to)),
    "close": lambda s, c, a: ok(handover.close_handover(s, c.actor, a.code)),
    "report": _handover_report,
}

register = group_register("handover", "shift handovers", "handover_command", _COMMANDS, _ACTIONS)
