"""Coating-line commands: registration, runs judged on film and
cure, material use and the coating report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import coating, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("coating", "coating lines")

group.calling(
    "line-create",
    "register a coating line with film and cure windows",
    coating.register_line,
    ("--code", _REQ),
    ("--name", _REQ),
    ("--kind", {"required": True, "choices": specs.COATING_KINDS}),
    ("--film-min-micron", _REQ_INT),
    ("--film-max-micron", _REQ_INT),
    ("--cure-min-c", {"type": int, "default": 0}),
    ("--cure-max-c", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    fields=("code", "name", "kind", "film_min_micron", "film_max_micron"),
    kwargs=("cure_min_c", "cure_max_c", "notes"),
)
group.listing(
    "line-list",
    "list coating lines",
    "lines",
    coating.lines,
    ("--kind", {"choices": specs.COATING_KINDS}),
    ("--status", {"choices": specs.COATING_LINE_STATUSES}),
    filters=("kind", "status"),
)
group.showing("line-show", "show a line with runs and materials", coating.line)
group.status(
    "line-status",
    "move a line to a new status",
    coating.set_line_status,
    specs.COATING_LINE_STATUSES,
)


def _run_record(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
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


group.add(
    "run-record",
    "record a coating run",
    ("--code", _REQ),
    ("--line", _REQ),
    ("--part", _REQ),
    ("--quantity", _REQ_INT),
    ("--film-micron", _REQ_INT),
    ("--cure-temp-c", {"type": int, "default": 0}),
    ("--run-on", _EMPTY),
    action=_run_record,
)
group.calling(
    "material-record",
    "record coating material used",
    coating.record_material,
    ("--code", _REQ),
    ("--line", _REQ),
    ("--kg", _REQ_INT),
    ("--used-on", _EMPTY),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    fields=("code", "line", "kg"),
    kwargs=("cost_cents", "notes"),
    optional=("used_on",),
)
group.add(
    "report",
    "coating report",
    action=lambda s, c, a: ok(coating.coating_report(s)),
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the coating command group."""
    return group.register(sub)
