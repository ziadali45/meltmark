"""Dust-collector commands: open inspections, record component
findings, report the verdict, and list overdue units."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import dust, specs
from meltmark.cli_common import EMPTY_DEFAULT, REQUIRED, Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_DUST_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "open a dust-collector inspection",
        ("--code", REQUIRED),
        ("--unit", REQUIRED),
        ("--differential-pressure-pa", {"required": True, "type": int}),
        ("--area", EMPTY_DEFAULT),
        ("--inlet-temp-c", {"type": int}),
        ("--inspected-on", EMPTY_DEFAULT),
        ("--notes", EMPTY_DEFAULT),
    ),
    (
        "list",
        "list dust-collector inspections",
        ("--unit", EMPTY_DEFAULT),
        ("--status", {"choices": specs.DUST_STATUSES}),
    ),
    ("show", "show an inspection with its findings", "code"),
    (
        "finding",
        "record one component finding",
        ("--code", REQUIRED),
        ("--inspection", REQUIRED),
        ("--component", {"required": True, "choices": specs.COLLECTOR_COMPONENTS}),
        ("--condition", {"required": True, "choices": specs.COLLECTOR_CONDITIONS}),
        ("--note", EMPTY_DEFAULT),
    ),
    ("report-inspection", "report an inspection; exit 1 if action required", "code"),
    ("report", "dust report with overdue units", ("--as-of", EMPTY_DEFAULT)),
)


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        dust.create_inspection(
            s,
            c.actor,
            a.code,
            a.unit,
            a.differential_pressure_pa,
            area=a.area,
            inlet_temp_c=a.inlet_temp_c,
            inspected_on=a.inspected_on or None,
            notes=a.notes,
        )
    )


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = dust.report_inspection(s, c.actor, a.code)
    return result, 0 if result["verdict"] == "normal" else 1


_DUST_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok({"inspections": dust.list_inspections(s, a.unit or None, a.status)}),
    "show": lambda s, c, a: ok(dust.get_inspection(s, a.code)),
    "finding": lambda s, c, a: ok(
        dust.record_finding(s, c.actor, a.code, a.inspection, a.component, a.condition, a.note)
    ),
    "report-inspection": _report,
    "report": lambda s, c, a: ok(dust.dust_report(s, a.as_of or None)),
}

register = group_register(
    "dust", "dust-collector inspections", "dust_command", _DUST_COMMANDS, _DUST_ACTIONS
)
