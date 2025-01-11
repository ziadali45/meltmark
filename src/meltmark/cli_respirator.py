"""Respirator fit-test commands: open tests, record protocol
exercises, report the verdict, and list overdue retests."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import respirator, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_FIT_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "open a respirator fit test",
        ("--code", _REQ),
        ("--worker", _REQ),
        ("--mask-model", _REQ),
        ("--kind", {"choices": specs.RESPIRATOR_KINDS, "default": "half_mask"}),
        ("--method", {"choices": specs.FIT_METHODS, "default": "quantitative"}),
        ("--area", _EMPTY),
        ("--mask-size", _EMPTY),
        ("--tested-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list respirator fit tests",
        ("--worker", _EMPTY),
        ("--kind", {"choices": specs.RESPIRATOR_KINDS}),
        ("--status", {"choices": specs.FIT_STATUSES}),
    ),
    ("show", "show a fit test with its exercises", "code"),
    (
        "exercise",
        "record one protocol exercise",
        ("--code", _REQ),
        ("--test", _REQ),
        ("--exercise", {"required": True, "choices": specs.FIT_EXERCISES}),
        ("--fit-factor", {"type": int}),
        ("--result", {"choices": ("pass", "fail"), "default": ""}),
    ),
    ("report-test", "report a fit test; exit 1 on fail", "code"),
    (
        "report",
        "fit-test report with overdue retests",
        ("--as-of", _EMPTY),
    ),
)


def _create_fit_test(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        respirator.create_fit_test(
            s,
            c.actor,
            a.code,
            a.worker,
            a.mask_model,
            kind=a.kind,
            method=a.method,
            area=a.area,
            mask_size=a.mask_size,
            tested_on=a.tested_on or None,
            notes=a.notes,
        )
    )


def _report_fit_test(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = respirator.report_fit_test(s, c.actor, a.code)
    return result, 0 if result["verdict"] == "pass" else 1


_FIT_ACTIONS: Actions = {
    "create": _create_fit_test,
    "list": lambda s, c, a: ok(
        {"fit_tests": respirator.list_fit_tests(s, a.worker or None, a.kind, a.status)}
    ),
    "show": lambda s, c, a: ok(respirator.get_fit_test(s, a.code)),
    "exercise": lambda s, c, a: ok(
        respirator.record_exercise(
            s, c.actor, a.code, a.test, a.exercise, fit_factor=a.fit_factor, result=a.result
        )
    ),
    "report-test": _report_fit_test,
    "report": lambda s, c, a: ok(respirator.respirator_report(s, a.as_of or None)),
}

register = group_register(
    "respirator", "respirator fit testing", "respirator_command", _FIT_COMMANDS, _FIT_ACTIONS
)
