"""Stopper-rod commands: stock, heat service and the
replacement report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import rods, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group

group = Group("rods", "ladle stopper rods")

group.calling(
    "create",
    "register a stopper rod",
    rods.create_rod,
    ("--code", _REQ),
    ("--material", {"required": True, "choices": specs.ROD_MATERIALS}),
    ("--rated-heats", _REQ_INT),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    fields=("code", "material", "rated_heats"),
    kwargs=("cost_cents", "notes"),
)
group.listing(
    "list",
    "list rods, optionally by status",
    "rods",
    rods.list_rods,
    ("--status", {"choices": specs.ROD_STATUSES}),
    filters=("status",),
)
group.showing("show", "show one rod with heats served", rods.get_rod)
group.calling(
    "heat",
    "record one heat served by a rod",
    rods.record_heat,
    ("--code", _REQ),
    ("--rod", _REQ),
    ("--heat", _REQ),
    ("--verdict", {"required": True, "choices": specs.ROD_VERDICTS}),
    ("--used-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "rod", "heat", "verdict"),
    kwargs=("notes",),
    optional=("used_on",),
    bad_field="verdict",
    bad_values=("cracked", "failed"),
)
group.reporting("report", "census and replacement-due rods", rods.report, "replacement_due")


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the rods command group."""
    return group.register(sub)
