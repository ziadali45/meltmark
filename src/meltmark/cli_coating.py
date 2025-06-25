"""Coating-line commands: registration, runs judged on film and
cure, material use and the coating report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import coating, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_COATING_COMMANDS: tuple[Command, ...] = (
    (
        "line-create",
        "register a coating line with film and cure windows",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--kind", {"required": True, "choices": specs.COATING_KINDS}),
        ("--film-min-micron", {"required": True, "type": int}),
        ("--film-max-micron", {"required": True, "type": int}),
        ("--cure-min-c", {"type": int, "default": 0}),
        ("--cure-max-c", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "line-list",
        "list coating lines",
        ("--kind", {"choices": specs.COATING_KINDS}),
        ("--status", {"choices": specs.COATING_LINE_STATUSES}),
    ),
    ("line-show", "show a line with runs and materials", "code"),
    (
        "line-status",
        "move a line to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.COATING_LINE_STATUSES}),
    ),
    (
        "run-record",
        "record a coating run",
        ("--code", _REQ),
        ("--line", _REQ),
        ("--part", _REQ),
        ("--quantity", {"required": True, "type": int}),
        ("--film-micron", {"required": True, "type": int}),
        ("--cure-temp-c", {"type": int, "default": 0}),
        ("--run-on", _EMPTY),
    ),
    (
        "material-record",
        "record coating material used",
        ("--code", _REQ),
        ("--line", _REQ),
        ("--kg", {"required": True, "type": int}),
        ("--used-on", _EMPTY),
        ("--cost-cents", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    ("report", "coating report"),
)


def _line_create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        coating.register_line(
            s,
            c.actor,
            a.code,
            a.name,
            a.kind,
            a.film_min_micron,
            a.film_max_micron,
            cure_min_c=a.cure_min_c,
            cure_max_c=a.cure_max_c,
            notes=a.notes,
        )
    )


def _run_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = coating.record_run(
        s,
        c.actor,
        a.code,
        a.line,
        a.part,
        a.quantity,
        a.film_micron,
        cure_temp_c=a.cure_temp_c,
        run_on=a.run_on or None,
    )
    return result, 1 if result["recorded_run"]["verdict"] == "action_required" else 0


def _material_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        coating.record_material(
            s,
            c.actor,
            a.code,
            a.line,
            a.kg,
            used_on=a.used_on or None,
            cost_cents=a.cost_cents,
            notes=a.notes,
        )
    )


_COATING_ACTIONS: Actions = {
    "line-create": _line_create,
    "line-list": lambda s, c, a: ok({"lines": coating.lines(s, a.kind, a.status)}),
    "line-show": lambda s, c, a: ok(coating.line(s, a.code)),
    "line-status": lambda s, c, a: ok(coating.set_line_status(s, c.actor, a.code, a.status)),
    "run-record": _run_record,
    "material-record": _material_record,
    "report": lambda s, c, a: ok(coating.coating_report(s)),
}

register = group_register(
    "coating", "coating lines", "coating_command", _COATING_COMMANDS, _COATING_ACTIONS
)
