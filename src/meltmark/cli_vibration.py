"""Vibration survey commands: open, read, close, trend, report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, vibration
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "open a vibration survey",
        ("--code", _REQ),
        ("--machine", _REQ),
        ("--zone-b-milli", {"type": int, "required": True}),
        ("--zone-c-milli", {"type": int, "required": True}),
        ("--zone-d-milli", {"type": int, "required": True}),
        ("--surveyed-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list vibration surveys",
        ("--machine", _EMPTY),
        ("--status", {"choices": specs.SURVEY_STATUSES}),
    ),
    ("show", "show a survey with readings", "code"),
    (
        "reading",
        "record one velocity reading",
        ("--code", _REQ),
        ("--survey", _REQ),
        ("--point", _REQ),
        ("--axis", {"required": True, "choices": specs.MEASUREMENT_AXES}),
        ("--velocity-milli", {"type": int, "required": True}),
    ),
    ("close", "close a survey on its worst zone", "code"),
    ("trend", "closed survey trend for a machine", "machine"),
    ("report", "vibration survey report"),
)


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        vibration.create_survey(
            s,
            c.actor,
            a.code,
            a.machine,
            a.zone_b_milli,
            a.zone_c_milli,
            a.zone_d_milli,
            surveyed_on=a.surveyed_on or None,
            notes=a.notes,
        )
    )


def _close(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = vibration.close_survey(s, c.actor, a.code)
    return result, 1 if result["worst_zone"] in ("C", "D") else 0


def _trend(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    trend = vibration.machine_trend(s, a.machine)
    worsened = trend["zone_change"] is not None and int(trend["zone_change"]) > 0
    return trend, 1 if worsened else 0


_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok({"surveys": vibration.list_surveys(s, a.machine or None, a.status)}),
    "show": lambda s, c, a: ok(vibration.get_survey(s, a.code)),
    "reading": lambda s, c, a: ok(
        vibration.record_reading(s, c.actor, a.code, a.survey, a.point, a.axis, a.velocity_milli)
    ),
    "close": _close,
    "trend": _trend,
    "report": lambda s, c, a: ok(vibration.vibration_report(s)),
}

register = group_register(
    "vibration", "vibration surveys", "vibration_command", _COMMANDS, _ACTIONS
)
