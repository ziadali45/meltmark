"""Die-casting commands: cells, dies, production runs, die
service and the service-due report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import die_casting, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_COMMANDS: tuple[Command, ...] = (
    (
        "cell-create",
        "register a die-casting cell by clamp force",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--clamp-tonnes", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "cell-list",
        "list cells with run yield",
        ("--status", {"choices": specs.DIE_CELL_STATUSES}),
    ),
    ("cell-show", "show one cell with its runs", "code"),
    (
        "cell-status",
        "move a cell to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.DIE_CELL_STATUSES}),
    ),
    (
        "die-create",
        "register a casting die with its service interval",
        ("--code", _REQ),
        ("--part", _EMPTY),
        ("--cavities", {"type": int, "default": 1}),
        ("--service-interval-shots", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "die-list",
        "list dies with shots to service",
        ("--status", {"choices": specs.DIE_STATUSES}),
    ),
    ("die-show", "show one die with its runs", "code"),
    (
        "die-status",
        "move a die to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.DIE_STATUSES}),
    ),
    ("die-service", "reset the shot counter after die service", "code"),
    (
        "run-record",
        "record one production run; shots advance the die counter",
        ("--code", _REQ),
        ("--cell", _REQ),
        ("--die", _REQ),
        ("--shots", {"required": True, "type": int}),
        ("--good-castings", {"required": True, "type": int}),
        ("--alloy", _EMPTY),
        ("--scrap-castings", {"type": int, "default": 0}),
        ("--cycle-seconds", {"type": int, "default": 0}),
        ("--die-temp-c", {"type": int, "default": 0}),
        ("--run-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "cell yield and dies due for service"),
)


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = die_casting.report(s)
    bad = report["service_due"] or report["low_yield"]
    return report, 1 if bad else 0


_ACTIONS: Actions = {
    "cell-create": lambda s, c, a: ok(
        die_casting.create_cell(
            s, c.actor, a.code, a.name, clamp_tonnes=a.clamp_tonnes, notes=a.notes
        )
    ),
    "cell-list": lambda s, c, a: ok({"cells": die_casting.list_cells(s, a.status)}),
    "cell-show": lambda s, c, a: ok(die_casting.get_cell(s, a.code)),
    "cell-status": lambda s, c, a: ok(die_casting.set_cell_status(s, c.actor, a.code, a.status)),
    "die-create": lambda s, c, a: ok(
        die_casting.create_die(
            s,
            c.actor,
            a.code,
            part_number=a.part,
            cavities=a.cavities,
            service_interval_shots=a.service_interval_shots,
            notes=a.notes,
        )
    ),
    "die-list": lambda s, c, a: ok({"dies": die_casting.list_dies(s, a.status)}),
    "die-show": lambda s, c, a: ok(die_casting.get_die(s, a.code)),
    "die-status": lambda s, c, a: ok(die_casting.set_die_status(s, c.actor, a.code, a.status)),
    "die-service": lambda s, c, a: ok(die_casting.service_die(s, c.actor, a.code)),
    "run-record": lambda s, c, a: ok(
        die_casting.record_run(
            s,
            c.actor,
            a.code,
            a.cell,
            a.die,
            a.shots,
            a.good_castings,
            alloy_code=a.alloy,
            scrap_castings=a.scrap_castings,
            cycle_seconds=a.cycle_seconds,
            die_temp_c=a.die_temp_c,
            run_on=a.run_on or None,
            notes=a.notes,
        )
    ),
    "report": _report,
}


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the die-casting command group."""
    return group_register(
        "die-casting", "die-casting cells and dies", "die_casting_command", _COMMANDS, _ACTIONS
    )(sub)
