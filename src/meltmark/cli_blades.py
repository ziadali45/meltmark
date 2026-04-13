"""Saw blade commands: register, cut log, sharpening events
and the fleet life report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import blades, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group

group = Group("blades", "cut-off saw blades")

group.calling(
    "create",
    "register a saw blade with its rated cut life",
    blades.create_blade,
    ("--code", _REQ),
    ("--kind", {"required": True, "choices": specs.BLADE_KINDS}),
    ("--diameter-mm", _REQ_INT),
    ("--rated-cuts", _REQ_INT),
    ("--teeth", {"type": int, "default": 0}),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    fields=("code", "kind", "diameter_mm", "rated_cuts"),
    kwargs=("teeth", "cost_cents", "notes"),
)
group.listing(
    "list",
    "list blades, optionally by status",
    "blades",
    blades.list_blades,
    ("--status", {"choices": specs.BLADE_STATUSES}),
    filters=("status",),
)
group.showing("show", "show one blade with cuts and events", blades.get_blade)
group.status(
    "status", "move a blade between statuses", blades.set_blade_status, specs.BLADE_STATUSES
)
group.calling(
    "cuts-record",
    "log a batch of cuts against a blade",
    blades.record_cuts,
    ("--code", _REQ),
    ("--blade", _REQ),
    ("--part", _REQ),
    ("--cuts", _REQ_INT),
    ("--material", _EMPTY),
    ("--cut-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "blade", "part", "cuts"),
    kwargs=("material", "notes"),
    optional=("cut_on",),
)
group.calling(
    "event-record",
    "record sharpening, repair or inspection",
    blades.record_event,
    ("--code", _REQ),
    ("--blade", _REQ),
    ("--event", {"required": True, "choices": specs.BLADE_EVENTS}),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--event-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "blade", "event"),
    kwargs=("cost_cents", "notes"),
    optional=("event_on",),
)
group.reporting(
    "report",
    "fleet census, cost per cut and life flags",
    blades.report,
    "over_rated_life",
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the blades command group."""
    return group.register(sub)
