"""Uncertainty budget commands: open, add components, evaluate."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, uncertainty
from meltmark.cli_common import EMPTY_DEFAULT as EMPTY_DEFAULT
from meltmark.cli_common import REQUIRED as REQUIRED
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_UNCERTAINTY_COMMANDS: tuple[Command, ...] = (
    (
        "add",
        "open an uncertainty budget for an instrument",
        ("--code", REQUIRED),
        ("--instrument", REQUIRED),
        ("--measurand", REQUIRED),
        ("--measured-on", REQUIRED),
        ("--coverage-k", {"type": int, "default": 2}),
        ("--notes", EMPTY_DEFAULT),
    ),
    ("show", "show one budget evaluated", "code"),
    ("list", "list budgets evaluated, newest first", ("--instrument", EMPTY_DEFAULT)),
    (
        "component-add",
        "add one uncertainty component to a budget",
        "code",
        ("--component-code", REQUIRED),
        ("--source", {"required": True, "choices": specs.UNCERTAINTY_SOURCES}),
        ("--distribution", {"required": True, "choices": specs.UNCERTAINTY_DISTRIBUTIONS}),
        ("--half-width-milli", {"required": True, "type": int}),
        ("--basis", EMPTY_DEFAULT),
    ),
    ("report", "latest budget per instrument judged, gaps named"),
)


def _uncertainty_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = uncertainty.uncertainty_report(s)
    flagged = bool(result["inadequate"] or result["without_budget"])
    return result, 1 if flagged else 0


_ACTIONS: Actions = {
    "add": lambda s, c, a: ok(
        uncertainty.create_budget(
            s,
            c.actor,
            a.code,
            a.instrument,
            a.measurand,
            a.measured_on,
            coverage_k=a.coverage_k,
            notes=a.notes,
        )
    ),
    "show": lambda s, c, a: ok(uncertainty.get_budget(s, a.code)),
    "list": lambda s, c, a: ok({"budgets": uncertainty.list_budgets(s, a.instrument or None)}),
    "component-add": lambda s, c, a: ok(
        uncertainty.add_component(
            s,
            c.actor,
            a.component_code,
            a.code,
            a.source,
            a.distribution,
            a.half_width_milli,
            basis=a.basis,
        )
    ),
    "report": _uncertainty_report,
}

register = group_register(
    "uncertainty",
    "calibration uncertainty budgets",
    "uncertainty_command",
    _UNCERTAINTY_COMMANDS,
    _ACTIONS,
)
