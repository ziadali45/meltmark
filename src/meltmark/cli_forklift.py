"""Forklift commands: open pre-shift inspections, record checklist
findings, report the verdict, and list trucks out of service."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import forklift, specs
from meltmark.cli_common import EMPTY_DEFAULT, REQUIRED, Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_TRUCK_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "open a forklift pre-shift inspection",
        ("--code", REQUIRED),
        ("--truck", REQUIRED),
        ("--operator", REQUIRED),
        ("--shift", EMPTY_DEFAULT),
        ("--hour-meter", {"type": int}),
        ("--inspected-on", EMPTY_DEFAULT),
        ("--notes", EMPTY_DEFAULT),
    ),
    (
        "list",
        "list forklift inspections",
        ("--truck", EMPTY_DEFAULT),
        ("--status", {"choices": specs.FORKLIFT_STATUSES}),
    ),
    ("show", "show an inspection with its findings", "code"),
    (
        "finding",
        "record one checklist finding",
        ("--code", REQUIRED),
        ("--inspection", REQUIRED),
        ("--component", {"required": True, "choices": specs.FORKLIFT_COMPONENTS}),
        ("--condition", {"required": True, "choices": specs.FORKLIFT_CONDITIONS}),
        ("--note", EMPTY_DEFAULT),
    ),
    ("report-inspection", "report an inspection; exit 1 unless fit", "code"),
    ("report", "forklift fleet report", ("--as-of", EMPTY_DEFAULT)),
)


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        forklift.create_inspection(
            s,
            c.actor,
            a.code,
            a.truck,
            a.operator,
            shift=a.shift,
            hour_meter=a.hour_meter,
            inspected_on=a.inspected_on or None,
            notes=a.notes,
        )
    )


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = forklift.report_inspection(s, c.actor, a.code)
    return result, 0 if result["verdict"] == "fit" else 1


_TRUCK_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok(
        {"inspections": forklift.list_inspections(s, a.truck or None, a.status)}
    ),
    "show": lambda s, c, a: ok(forklift.get_inspection(s, a.code)),
    "finding": lambda s, c, a: ok(
        forklift.record_finding(s, c.actor, a.code, a.inspection, a.component, a.condition, a.note)
    ),
    "report-inspection": _report,
    "report": lambda s, c, a: ok(forklift.forklift_report(s, a.as_of or None)),
}

register = group_register(
    "forklift",
    "forklift pre-shift inspections",
    "forklift_command",
    _TRUCK_COMMANDS,
    _TRUCK_ACTIONS,
)
