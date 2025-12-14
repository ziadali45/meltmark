"""Pressure-vessel commands: register, thickness readings,
examinations and the remaining-life report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import pressure_vessels, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("pressure-vessels", "pressure vessels")

group.add(
    "vessel-create",
    "register a pressure vessel with its wall limits",
    ("--code", _REQ),
    ("--location", _REQ),
    ("--kind", {"required": True, "choices": specs.VESSEL_KINDS}),
    ("--design-pressure-kpa", _REQ_INT),
    ("--nominal-thickness-milli-mm", _REQ_INT),
    ("--minimum-thickness-milli-mm", _REQ_INT),
    ("--commissioned-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        pressure_vessels.create_vessel(
            s,
            c.actor,
            a.code,
            a.location,
            a.kind,
            a.design_pressure_kpa,
            a.nominal_thickness_milli_mm,
            a.minimum_thickness_milli_mm,
            commissioned_on=a.commissioned_on or None,
            notes=a.notes,
        )
    ),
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
group.add(
    "reading-record",
    "record an ultrasonic thickness reading",
    ("--code", _REQ),
    ("--vessel", _REQ),
    ("--thickness-milli-mm", _REQ_INT),
    ("--point", _EMPTY),
    ("--measured-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        pressure_vessels.record_reading(
            s,
            c.actor,
            a.code,
            a.vessel,
            a.thickness_milli_mm,
            point=a.point,
            measured_on=a.measured_on or None,
            notes=a.notes,
        )
    ),
)
group.add(
    "examination-record",
    "record a statutory examination",
    ("--code", _REQ),
    ("--vessel", _REQ),
    ("--examination-kind", {"required": True, "choices": specs.EXAMINATION_KINDS}),
    ("--result", {"required": True, "choices": specs.EXAMINATION_RESULTS}),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--examined-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        pressure_vessels.record_examination(
            s,
            c.actor,
            a.code,
            a.vessel,
            a.examination_kind,
            a.result,
            cost_cents=a.cost_cents,
            examined_on=a.examined_on or None,
            notes=a.notes,
        )
    ),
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
