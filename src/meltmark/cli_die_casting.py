"""Die-casting commands: cells, dies, production runs, die
service and the service-due report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import die_casting, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group

group = Group("die-casting", "die-casting cells and dies")

group.calling(
    "cell-create",
    "register a die-casting cell by clamp force",
    die_casting.create_cell,
    ("--code", _REQ),
    ("--name", _REQ),
    ("--clamp-tonnes", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    fields=("code", "name"),
    kwargs=("clamp_tonnes", "notes"),
)
group.listing(
    "cell-list",
    "list cells with run yield",
    "cells",
    die_casting.list_cells,
    ("--status", {"choices": specs.DIE_CELL_STATUSES}),
    filters=("status",),
)
group.showing("cell-show", "show one cell with its runs", die_casting.get_cell)
group.status(
    "cell-status",
    "move a cell to a new status",
    die_casting.set_cell_status,
    specs.DIE_CELL_STATUSES,
)
group.calling(
    "die-create",
    "register a casting die with its service interval",
    die_casting.create_die,
    ("--code", _REQ),
    ("--part", _EMPTY),
    ("--cavities", {"type": int, "default": 1}),
    ("--service-interval-shots", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    fields=("code",),
    kwargs=("cavities", "service_interval_shots", "notes"),
    renames={"part": "part_number"},
)
group.listing(
    "die-list",
    "list dies with shots to service",
    "dies",
    die_casting.list_dies,
    ("--status", {"choices": specs.DIE_STATUSES}),
    filters=("status",),
)
group.showing("die-show", "show one die with its runs", die_casting.get_die)
group.status(
    "die-status", "move a die to a new status", die_casting.set_die_status, specs.DIE_STATUSES
)
group.calling(
    "die-service",
    "reset the shot counter after die service",
    die_casting.service_die,
    "code",
    fields=("code",),
)
group.calling(
    "run-record",
    "record one production run; shots advance the die counter",
    die_casting.record_run,
    ("--code", _REQ),
    ("--cell", _REQ),
    ("--die", _REQ),
    ("--shots", _REQ_INT),
    ("--good-castings", _REQ_INT),
    ("--alloy", _EMPTY),
    ("--scrap-castings", {"type": int, "default": 0}),
    ("--cycle-seconds", {"type": int, "default": 0}),
    ("--die-temp-c", {"type": int, "default": 0}),
    ("--run-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "cell", "die", "shots", "good_castings"),
    kwargs=("scrap_castings", "cycle_seconds", "die_temp_c", "notes"),
    optional=("run_on",),
    renames={"alloy": "alloy_code"},
)
group.reporting(
    "report",
    "cell yield and dies due for service",
    die_casting.report,
    "service_due",
    "low_yield",
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the die-casting command group."""
    return group.register(sub)
