"""Saw blade commands: register, cut log, sharpening events
and the fleet life report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import blades, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("blades", "cut-off saw blades")

group.add(
    "create",
    "register a saw blade with its rated cut life",
    ("--code", _REQ),
    ("--kind", {"required": True, "choices": specs.BLADE_KINDS}),
    ("--diameter-mm", _REQ_INT),
    ("--rated-cuts", _REQ_INT),
    ("--teeth", {"type": int, "default": 0}),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        blades.create_blade(
            s,
            c.actor,
            a.code,
            a.kind,
            a.diameter_mm,
            a.rated_cuts,
            teeth=a.teeth,
            cost_cents=a.cost_cents,
            notes=a.notes,
        )
    ),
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
group.add(
    "cuts-record",
    "log a batch of cuts against a blade",
    ("--code", _REQ),
    ("--blade", _REQ),
    ("--part", _REQ),
    ("--cuts", _REQ_INT),
    ("--material", _EMPTY),
    ("--cut-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        blades.record_cuts(
            s,
            c.actor,
            a.code,
            a.blade,
            a.part,
            a.cuts,
            material=a.material,
            cut_on=a.cut_on or None,
            notes=a.notes,
        )
    ),
)
group.add(
    "event-record",
    "record sharpening, repair or inspection",
    ("--code", _REQ),
    ("--blade", _REQ),
    ("--event", {"required": True, "choices": specs.BLADE_EVENTS}),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--event-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        blades.record_event(
            s,
            c.actor,
            a.code,
            a.blade,
            a.event,
            cost_cents=a.cost_cents,
            event_on=a.event_on or None,
            notes=a.notes,
        )
    ),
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
