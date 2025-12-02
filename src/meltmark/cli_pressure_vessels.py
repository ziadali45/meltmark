"""Pressure-vessel commands: register, thickness readings,
examinations and the remaining-life report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import pressure_vessels, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import (
    Actions,
    Command,
    group_register,
    list_action,
    ok,
    report_action,
    show_action,
    status_action,
)

_COMMANDS: tuple[Command, ...] = (
    (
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
    ),
    (
        "vessel-list",
        "list vessels with corrosion rate and remaining life",
        ("--status", {"choices": specs.VESSEL_STATUSES}),
    ),
    ("vessel-show", "show one vessel with readings and examinations", "code"),
    (
        "vessel-status",
        "move a vessel to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.VESSEL_STATUSES}),
    ),
    (
        "reading-record",
        "record an ultrasonic thickness reading",
        ("--code", _REQ),
        ("--vessel", _REQ),
        ("--thickness-milli-mm", _REQ_INT),
        ("--point", _EMPTY),
        ("--measured-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "examination-record",
        "record a statutory examination",
        ("--code", _REQ),
        ("--vessel", _REQ),
        ("--examination-kind", {"required": True, "choices": specs.EXAMINATION_KINDS}),
        ("--result", {"required": True, "choices": specs.EXAMINATION_RESULTS}),
        ("--cost-cents", {"type": int, "default": 0}),
        ("--examined-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "condemned vessels, short life, overdue examinations"),
)

_ACTIONS: Actions = {
    "vessel-create": lambda s, c, a: ok(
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
    "vessel-list": list_action("pressure_vessels", pressure_vessels.list_vessels, "status"),
    "vessel-show": show_action(pressure_vessels.get_vessel),
    "vessel-status": status_action(pressure_vessels.set_vessel_status),
    "reading-record": lambda s, c, a: ok(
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
    "examination-record": lambda s, c, a: ok(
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
    "report": report_action(
        pressure_vessels.report, "condemned", "examination_overdue", "failed_examinations"
    ),
}


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the pressure-vessel command group."""
    return group_register(
        "pressure-vessels", "pressure vessels", "pressure_vessels_command", _COMMANDS, _ACTIONS
    )(sub)
