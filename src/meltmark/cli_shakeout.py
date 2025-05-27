"""Shakeout-line commands: registration, runs judged on
temperature and cooling, sand returns and the report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import shakeout, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_SHAKEOUT_COMMANDS: tuple[Command, ...] = (
    (
        "line-create",
        "register a shakeout line with temperature and cooling limits",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--temp-max-c", {"required": True, "type": int}),
        ("--cooling-min-minutes", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "line-list",
        "list shakeout lines",
        ("--status", {"choices": specs.SHAKEOUT_LINE_STATUSES}),
    ),
    ("line-show", "show a line with runs and sand returns", "code"),
    (
        "line-status",
        "move a line to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.SHAKEOUT_LINE_STATUSES}),
    ),
    (
        "run-record",
        "record a shakeout run",
        ("--code", _REQ),
        ("--line", _REQ),
        ("--part", _REQ),
        ("--quantity", {"required": True, "type": int}),
        ("--temp-c", {"required": True, "type": int}),
        ("--cooling-minutes", {"type": int, "default": 0}),
        ("--run-on", _EMPTY),
    ),
    (
        "sand-return",
        "record moulding sand returned",
        ("--code", _REQ),
        ("--line", _REQ),
        ("--kg", {"required": True, "type": int}),
        ("--returned-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "shakeout report"),
)


def _line_create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        shakeout.register_line(
            s,
            c.actor,
            a.code,
            a.name,
            a.temp_max_c,
            cooling_min_minutes=a.cooling_min_minutes,
            notes=a.notes,
        )
    )


def _run_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = shakeout.record_run(
        s,
        c.actor,
        a.code,
        a.line,
        a.part,
        a.quantity,
        a.temp_c,
        cooling_minutes=a.cooling_minutes,
        run_on=a.run_on or None,
    )
    return result, 1 if result["recorded_run"]["verdict"] == "action_required" else 0


def _sand_return(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        shakeout.record_sand_return(
            s,
            c.actor,
            a.code,
            a.line,
            a.kg,
            returned_on=a.returned_on or None,
            notes=a.notes,
        )
    )


_SHAKEOUT_ACTIONS: Actions = {
    "line-create": _line_create,
    "line-list": lambda s, c, a: ok({"lines": shakeout.lines(s, a.status)}),
    "line-show": lambda s, c, a: ok(shakeout.line(s, a.code)),
    "line-status": lambda s, c, a: ok(shakeout.set_line_status(s, c.actor, a.code, a.status)),
    "run-record": _run_record,
    "sand-return": _sand_return,
    "report": lambda s, c, a: ok(shakeout.shakeout_report(s)),
}

register = group_register(
    "shakeout", "shakeout lines", "shakeout_command", _SHAKEOUT_COMMANDS, _SHAKEOUT_ACTIONS
)
