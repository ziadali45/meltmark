"""Thermography commands: surveys, hotspots graded by
load-corrected rise, resolution and the severity report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, thermography
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group

group = Group("thermography", "thermography surveys")

group.calling(
    "survey-create",
    "open a thermography survey of an asset",
    thermography.create_survey,
    ("--code", _REQ),
    ("--asset", _REQ),
    ("--asset-kind", {"required": True, "choices": specs.THERMOGRAPHY_ASSETS}),
    ("--ambient-tenth-c", _REQ_INT),
    ("--surveyed-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "asset", "asset_kind", "ambient_tenth_c"),
    kwargs=("notes",),
    optional=("surveyed_on",),
)
group.listing(
    "survey-list",
    "list surveys with open hotspot counts",
    "surveys",
    thermography.list_surveys,
)
group.showing("survey-show", "show one survey with its hotspots", thermography.get_survey)
group.calling(
    "hotspot-record",
    "record a hotspot, graded by load-corrected rise",
    thermography.record_hotspot,
    ("--code", _REQ),
    ("--survey", _REQ),
    ("--point", _REQ),
    ("--temperature-tenth-c", _REQ_INT),
    ("--reference-tenth-c", _REQ_INT),
    ("--load-bp", {"type": int, "default": 10_000}),
    ("--notes", _EMPTY),
    fields=("code", "survey", "point", "temperature_tenth_c", "reference_tenth_c"),
    kwargs=("load_bp", "notes"),
)
group.calling(
    "hotspot-resolve",
    "mark a hotspot repaired",
    thermography.resolve_hotspot,
    "code",
    ("--resolved-on", _EMPTY),
    fields=("code",),
    optional=("resolved_on",),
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
