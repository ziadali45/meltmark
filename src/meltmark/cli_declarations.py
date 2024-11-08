"""Material declaration commands: draft, substances, submit, decide."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import declarations, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "draft a material declaration",
        ("--code", _REQ),
        ("--part", _REQ),
        ("--part-weight-g", {"type": int, "required": True}),
        ("--customer", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list material declarations",
        ("--part", _EMPTY),
        ("--status", {"choices": specs.DECLARATION_STATUSES}),
    ),
    ("show", "show a declaration with substances", "code"),
    (
        "substance",
        "declare one substance",
        ("--code", _REQ),
        ("--declaration", _REQ),
        ("--name", _REQ),
        ("--category", {"required": True, "choices": specs.SUBSTANCE_CATEGORIES}),
        ("--mass-g", {"type": int, "required": True}),
        ("--cas", _EMPTY),
    ),
    ("submit", "submit a declaration", "code", "--submitted-on"),
    (
        "decide",
        "record the customer decision",
        "code",
        ("decision", {"choices": ("accepted", "rejected")}),
        ("--reason", _EMPTY),
        "--decided-on",
    ),
    ("report", "material declaration report"),
)


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        declarations.create_declaration(
            s,
            c.actor,
            a.code,
            a.part,
            a.part_weight_g,
            customer_code=a.customer,
            notes=a.notes,
        )
    )


def _decide(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = declarations.decide_declaration(s, c.actor, a.code, a.decision, a.reason, a.decided_on)
    return result, 1 if result["status"] == "rejected" else 0


_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok(
        {"declarations": declarations.list_declarations(s, a.part or None, a.status)}
    ),
    "show": lambda s, c, a: ok(declarations.get_declaration(s, a.code)),
    "substance": lambda s, c, a: ok(
        declarations.add_substance(
            s, c.actor, a.code, a.declaration, a.name, a.category, a.mass_g, a.cas
        )
    ),
    "submit": lambda s, c, a: ok(
        declarations.submit_declaration(s, c.actor, a.code, a.submitted_on)
    ),
    "decide": _decide,
    "report": lambda s, c, a: ok(declarations.declarations_report(s)),
}

register = group_register(
    "declarations", "material declarations", "declarations_command", _COMMANDS, _ACTIONS
)
