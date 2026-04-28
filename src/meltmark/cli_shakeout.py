"""Shakeout-line commands: registration, runs judged on
temperature and cooling, sand returns and the report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import shakeout, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("shakeout", "shakeout lines")

group.calling(
    "line-create",
    "register a shakeout line with temperature and cooling limits",
    shakeout.register_line,
    ("--code", _REQ),
    ("--name", _REQ),
    ("--temp-max-c", _REQ_INT),
    ("--cooling-min-minutes", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    fields=("code", "name", "temp_max_c"),
    kwargs=("cooling_min_minutes", "notes"),
)
group.listing(
    "line-list",
    "list shakeout lines",
    "lines",
    shakeout.lines,
    ("--status", {"choices": specs.SHAKEOUT_LINE_STATUSES}),
    filters=("status",),
)
group.showing("line-show", "show a line with runs and sand returns", shakeout.line)
group.status(
    "line-status",
    "move a line to a new status",
    shakeout.set_line_status,
    specs.SHAKEOUT_LINE_STATUSES,
)


def _run_record(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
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


group.add(
    "run-record",
    "record a shakeout run",
    ("--code", _REQ),
    ("--line", _REQ),
    ("--part", _REQ),
    ("--quantity", _REQ_INT),
    ("--temp-c", _REQ_INT),
    ("--cooling-minutes", {"type": int, "default": 0}),
    ("--run-on", _EMPTY),
    action=_run_record,
)
group.calling(
    "sand-return",
    "record moulding sand returned",
    shakeout.record_sand_return,
    ("--code", _REQ),
    ("--line", _REQ),
    ("--kg", _REQ_INT),
    ("--returned-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "line", "kg"),
    kwargs=("notes",),
    optional=("returned_on",),
)
group.add(
    "report",
    "shakeout report",
    action=lambda s, c, a: ok(shakeout.shakeout_report(s)),
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the shakeout command group."""
    return group.register(sub)
