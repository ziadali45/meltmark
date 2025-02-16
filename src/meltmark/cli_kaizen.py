"""Kaizen commands: submit, decide, actions, report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import kaizen, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_COMMANDS: tuple[Command, ...] = (
    (
        "submit",
        "submit an improvement suggestion",
        ("--code", _REQ),
        ("--title", _REQ),
        ("--category", {"required": True, "choices": specs.KAIZEN_CATEGORIES}),
        ("--proposer", _REQ),
        ("--area", _EMPTY),
        ("--annual-saving-cents", {"type": int, "default": 0}),
        ("--submitted-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list suggestions",
        ("--category", {"choices": specs.KAIZEN_CATEGORIES}),
        ("--status", {"choices": specs.KAIZEN_STATUSES}),
    ),
    ("show", "show a suggestion with actions", "code"),
    (
        "decide",
        "approve or reject a suggestion",
        "code",
        ("decision", {"choices": ("approved", "rejected")}),
        ("--reason", _EMPTY),
        "--decided-on",
    ),
    (
        "action",
        "add an implementation action",
        ("--code", _REQ),
        ("--suggestion", _REQ),
        ("--description", _REQ),
        ("--owner", _REQ),
        ("--due-on", _EMPTY),
    ),
    ("complete", "complete an implementation action", "code", "--done-on"),
    ("report", "kaizen participation and savings report"),
)


def _submit(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        kaizen.submit_suggestion(
            s,
            c.actor,
            a.code,
            a.title,
            a.category,
            a.proposer,
            area=a.area,
            annual_saving_cents=a.annual_saving_cents,
            submitted_on=a.submitted_on or None,
            notes=a.notes,
        )
    )


def _decide(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = kaizen.decide_suggestion(s, c.actor, a.code, a.decision, a.reason, a.decided_on)
    return result, 1 if result["status"] == "rejected" else 0


_ACTIONS: Actions = {
    "submit": _submit,
    "list": lambda s, c, a: ok({"suggestions": kaizen.list_suggestions(s, a.category, a.status)}),
    "show": lambda s, c, a: ok(kaizen.get_suggestion(s, a.code)),
    "decide": _decide,
    "action": lambda s, c, a: ok(
        kaizen.add_action(
            s, c.actor, a.code, a.suggestion, a.description, a.owner, a.due_on or None
        )
    ),
    "complete": lambda s, c, a: ok(kaizen.complete_action(s, c.actor, a.code, a.done_on)),
    "report": lambda s, c, a: ok(kaizen.kaizen_report(s)),
}

register = group_register("kaizen", "kaizen suggestions", "kaizen_command", _COMMANDS, _ACTIONS)
