"""Silica exposure commands: open samples, record timed readings,
report the TWA verdict, and summarise exposure by area."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import silica, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_SILICA_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "open a silica exposure sample",
        ("--code", _REQ),
        ("--area", _REQ),
        ("--task", {"required": True, "choices": specs.SILICA_TASKS}),
        ("--worker", _REQ),
        ("--sampled-on", _EMPTY),
        ("--shift-minutes", {"type": int, "default": 480}),
        ("--limit-ug-m3", {"type": int, "default": 50}),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list silica samples",
        ("--area", _EMPTY),
        ("--task", {"choices": specs.SILICA_TASKS}),
        ("--status", {"choices": specs.SILICA_STATUSES}),
    ),
    ("show", "show a sample with its readings", "code"),
    (
        "reading",
        "record a timed concentration reading",
        ("--code", _REQ),
        ("--sample", _REQ),
        ("--period-minutes", {"type": int, "required": True}),
        ("--concentration-ug-m3", {"type": int, "required": True}),
        ("--location", _EMPTY),
    ),
    ("report-sample", "report a sample; exit 1 over the limit", "code"),
    ("report", "silica exposure report by area"),
)


def _create_silica_sample(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        silica.create_sample(
            s,
            c.actor,
            a.code,
            a.area,
            a.task,
            a.worker,
            sampled_on=a.sampled_on or None,
            shift_minutes=a.shift_minutes,
            limit_ug_m3=a.limit_ug_m3,
            notes=a.notes,
        )
    )


def _report_silica_sample(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = silica.report_sample(s, c.actor, a.code)
    return result, 1 if result["verdict"] == "over_limit" else 0


_SILICA_ACTIONS: Actions = {
    "create": _create_silica_sample,
    "list": lambda s, c, a: ok(
        {"samples": silica.list_samples(s, a.area or None, a.task, a.status)}
    ),
    "show": lambda s, c, a: ok(silica.get_sample(s, a.code)),
    "reading": lambda s, c, a: ok(
        silica.record_reading(
            s, c.actor, a.code, a.sample, a.period_minutes, a.concentration_ug_m3, a.location
        )
    ),
    "report-sample": _report_silica_sample,
    "report": lambda s, c, a: ok(silica.silica_report(s)),
}

register = group_register(
    "silica", "respirable silica exposure", "silica_command", _SILICA_COMMANDS, _SILICA_ACTIONS
)
