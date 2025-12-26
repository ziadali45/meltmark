"""Thermography commands: surveys, hotspots graded by
load-corrected rise, resolution and the severity report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, thermography
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("thermography", "thermography surveys")

group.add(
    "survey-create",
    "open a thermography survey of an asset",
    ("--code", _REQ),
    ("--asset", _REQ),
    ("--asset-kind", {"required": True, "choices": specs.THERMOGRAPHY_ASSETS}),
    ("--ambient-tenth-c", _REQ_INT),
    ("--surveyed-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        thermography.create_survey(
            s,
            c.actor,
            a.code,
            a.asset,
            a.asset_kind,
            a.ambient_tenth_c,
            surveyed_on=a.surveyed_on or None,
            notes=a.notes,
        )
    ),
)
group.add(
    "survey-list",
    "list surveys with open hotspot counts",
    action=lambda s, c, a: ok({"surveys": thermography.list_surveys(s)}),
)
group.showing("survey-show", "show one survey with its hotspots", thermography.get_survey)
group.add(
    "hotspot-record",
    "record a hotspot, graded by load-corrected rise",
    ("--code", _REQ),
    ("--survey", _REQ),
    ("--point", _REQ),
    ("--temperature-tenth-c", _REQ_INT),
    ("--reference-tenth-c", _REQ_INT),
    ("--load-bp", {"type": int, "default": 10_000}),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        thermography.record_hotspot(
            s,
            c.actor,
            a.code,
            a.survey,
            a.point,
            a.temperature_tenth_c,
            a.reference_tenth_c,
            load_bp=a.load_bp,
            notes=a.notes,
        )
    ),
)
group.add(
    "hotspot-resolve",
    "mark a hotspot repaired",
    "code",
    ("--resolved-on", _EMPTY),
    action=lambda s, c, a: ok(
        thermography.resolve_hotspot(s, c.actor, a.code, resolved_on=a.resolved_on or None)
    ),
)
group.reporting(
    "report",
    "open hotspots by severity and worst rises",
    thermography.report,
    "assets_with_open",
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the thermography command group."""
    return group.register(sub)
