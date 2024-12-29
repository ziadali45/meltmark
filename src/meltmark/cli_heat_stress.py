"""Heat-stress commands: open WBGT surveys, record timed readings,
report the verdict, and summarise WBGT by area."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import heat_stress, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_HEAT_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "open a heat-stress WBGT survey",
        ("--code", _REQ),
        ("--area", _REQ),
        ("--category", {"required": True, "choices": specs.METABOLIC_CATEGORIES}),
        ("--worker", _REQ),
        ("--surveyed-on", _EMPTY),
        ("--shift-minutes", {"type": int, "default": 480}),
        ("--unacclimatised", {"action": "store_true"}),
        ("--limit-wbgt-milli", {"type": int}),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list heat-stress surveys",
        ("--area", _EMPTY),
        ("--category", {"choices": specs.METABOLIC_CATEGORIES}),
        ("--status", {"choices": specs.HEAT_STRESS_STATUSES}),
    ),
    ("show", "show a survey with its readings", "code"),
    (
        "reading",
        "record a timed WBGT reading",
        ("--code", _REQ),
        ("--survey", _REQ),
        ("--period-minutes", {"type": int, "required": True}),
        ("--wbgt-milli", {"type": int, "required": True}),
        ("--location", _EMPTY),
    ),
    ("report-survey", "report a survey; exit 1 over the limit", "code"),
    ("report", "heat-stress report by area"),
)


def _create_heat_survey(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        heat_stress.create_survey(
            s,
            c.actor,
            a.code,
            a.area,
            a.category,
            a.worker,
            surveyed_on=a.surveyed_on or None,
            shift_minutes=a.shift_minutes,
            acclimatised=not a.unacclimatised,
            limit_wbgt_milli=a.limit_wbgt_milli,
            notes=a.notes,
        )
    )


def _report_heat_survey(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = heat_stress.report_survey(s, c.actor, a.code)
    return result, 1 if result["verdict"] == "over_limit" else 0


_HEAT_ACTIONS: Actions = {
    "create": _create_heat_survey,
    "list": lambda s, c, a: ok(
        {"surveys": heat_stress.list_surveys(s, a.area or None, a.category, a.status)}
    ),
    "show": lambda s, c, a: ok(heat_stress.get_survey(s, a.code)),
    "reading": lambda s, c, a: ok(
        heat_stress.record_reading(
            s, c.actor, a.code, a.survey, a.period_minutes, a.wbgt_milli, a.location
        )
    ),
    "report-survey": _report_heat_survey,
    "report": lambda s, c, a: ok(heat_stress.heat_stress_report(s)),
}

register = group_register(
    "heat-stress", "heat-stress WBGT surveys", "heat_stress_command", _HEAT_COMMANDS, _HEAT_ACTIONS
)
