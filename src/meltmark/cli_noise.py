"""Noise dosimetry commands: open surveys, record timed levels,
report the dose verdict, and summarise dose by area."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import noise, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_NOISE_COMMANDS: tuple[Command, ...] = (
    (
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
    ),
    (
        "list",
        "list noise surveys",
        ("--area", _EMPTY),
        ("--task", {"choices": specs.NOISE_TASKS}),
        ("--status", {"choices": specs.NOISE_STATUSES}),
    ),
    ("show", "show a survey with its readings", "code"),
    (
        "reading",
        "record a timed sound-level reading",
        ("--code", _REQ),
        ("--survey", _REQ),
        ("--period-minutes", {"type": int, "required": True}),
        ("--level-db", {"type": int, "required": True}),
        ("--location", _EMPTY),
    ),
    ("report-survey", "report a survey; exit 1 over dose", "code"),
    ("report", "noise dose report by area"),
)


def _create_noise_survey(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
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
    )


def _report_noise_survey(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = noise.report_survey(s, c.actor, a.code)
    return result, 1 if result["verdict"] == "over_dose" else 0


_NOISE_ACTIONS: Actions = {
    "create": _create_noise_survey,
    "list": lambda s, c, a: ok(
        {"surveys": noise.list_surveys(s, a.area or None, a.task, a.status)}
    ),
    "show": lambda s, c, a: ok(noise.get_survey(s, a.code)),
    "reading": lambda s, c, a: ok(
        noise.record_reading(s, c.actor, a.code, a.survey, a.period_minutes, a.level_db, a.location)
    ),
    "report-survey": _report_noise_survey,
    "report": lambda s, c, a: ok(noise.noise_report(s)),
}

register = group_register(
    "noise", "noise dosimetry surveys", "noise_command", _NOISE_COMMANDS, _NOISE_ACTIONS
)
