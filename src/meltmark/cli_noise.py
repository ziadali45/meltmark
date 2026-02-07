"""Noise dosimetry commands: open surveys, record timed levels,
report the dose verdict, and summarise dose by area."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import noise, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("noise", "noise dosimetry surveys")

group.add(
    "create",
    "open a noise dosimetry survey",
    ("--code", _REQ),
    ("--area", _REQ),
    ("--task", {"required": True, "choices": specs.NOISE_TASKS}),
    ("--worker", _REQ),
    ("--surveyed-on", _EMPTY),
    ("--shift-minutes", {"type": int, "default": 480}),
    ("--criterion-db", {"type": int, "default": 85}),
    ("--exchange-db", {"type": int, "default": 3}),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        noise.create_survey(
            s,
            c.actor,
            a.code,
            a.area,
            a.task,
            a.worker,
            surveyed_on=a.surveyed_on or None,
            shift_minutes=a.shift_minutes,
            criterion_db=a.criterion_db,
            exchange_db=a.exchange_db,
            notes=a.notes,
        )
    ),
)
group.add(
    "list",
    "list noise surveys",
    ("--area", _EMPTY),
    ("--task", {"choices": specs.NOISE_TASKS}),
    ("--status", {"choices": specs.NOISE_STATUSES}),
    action=lambda s, c, a: ok({"surveys": noise.list_surveys(s, a.area or None, a.task, a.status)}),
)
group.showing("show", "show a survey with its readings", noise.get_survey)
group.add(
    "reading",
    "record a timed sound-level reading",
    ("--code", _REQ),
    ("--survey", _REQ),
    ("--period-minutes", _REQ_INT),
    ("--level-db", _REQ_INT),
    ("--location", _EMPTY),
    action=lambda s, c, a: ok(
        noise.record_reading(s, c.actor, a.code, a.survey, a.period_minutes, a.level_db, a.location)
    ),
)


def _report_survey(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    result = noise.report_survey(s, c.actor, a.code)
    return result, 1 if result["verdict"] == "over_dose" else 0


group.add(
    "report-survey",
    "report a survey; exit 1 over dose",
    "code",
    action=_report_survey,
)
group.add(
    "report",
    "noise dose report by area",
    action=lambda s, c, a: ok(noise.noise_report(s)),
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the noise command group."""
    return group.register(sub)
