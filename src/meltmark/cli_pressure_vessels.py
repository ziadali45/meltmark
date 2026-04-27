"""Pressure-vessel commands: register, thickness readings,
examinations and the remaining-life report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import pressure_vessels, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group

group = Group("pressure-vessels", "pressure vessels")

group.calling(
    "vessel-create",
    "register a pressure vessel with its wall limits",
    pressure_vessels.create_vessel,
    ("--code", _REQ),
    ("--location", _REQ),
    ("--kind", {"required": True, "choices": specs.VESSEL_KINDS}),
    ("--design-pressure-kpa", _REQ_INT),
    ("--nominal-thickness-milli-mm", _REQ_INT),
    ("--minimum-thickness-milli-mm", _REQ_INT),
    ("--commissioned-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=(
        "code",
        "location",
        "kind",
        "design_pressure_kpa",
        "nominal_thickness_milli_mm",
        "minimum_thickness_milli_mm",
    ),
    kwargs=("notes",),
    optional=("commissioned_on",),
)
group.listing(
    "vessel-list",
    "list vessels with corrosion rate and remaining life",
    "pressure_vessels",
    pressure_vessels.list_vessels,
    ("--status", {"choices": specs.VESSEL_STATUSES}),
    filters=("status",),
)
group.showing(
    "vessel-show",
    "show one vessel with readings and examinations",
    pressure_vessels.get_vessel,
)
group.status(
    "vessel-status",
    "move a vessel to a new status",
    pressure_vessels.set_vessel_status,
    specs.VESSEL_STATUSES,
)
group.calling(
    "reading-record",
    "record an ultrasonic thickness reading",
    pressure_vessels.record_reading,
    ("--code", _REQ),
    ("--vessel", _REQ),
    ("--thickness-milli-mm", _REQ_INT),
    ("--point", _EMPTY),
    ("--measured-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "vessel", "thickness_milli_mm"),
    kwargs=("point", "notes"),
    optional=("measured_on",),
)
group.calling(
    "examination-record",
    "record a statutory examination",
    pressure_vessels.record_examination,
    ("--code", _REQ),
    ("--vessel", _REQ),
    ("--examination-kind", {"required": True, "choices": specs.EXAMINATION_KINDS}),
    ("--result", {"required": True, "choices": specs.EXAMINATION_RESULTS}),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--examined-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "vessel", "examination_kind", "result"),
    kwargs=("cost_cents", "notes"),
    optional=("examined_on",),
)
group.reporting(
    "report",
    "condemned vessels, short life, overdue examinations",
    pressure_vessels.report,
    "condemned",
    "examination_overdue",
    "failed_examinations",
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the pressure-vessel command group."""
    return group.register(sub)
