"""Thermal analysis commands: record curves, analyse, report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, thermal
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "start a cooling curve sample",
        ("--code", _REQ),
        ("--sampled-on", _EMPTY),
        ("--heat", _EMPTY),
        ("--alloy", _EMPTY),
        ("--cup", {"choices": specs.CUP_KINDS, "default": "plain"}),
        ("--liquidus-min-c", {"type": int, "default": 0}),
        ("--liquidus-max-c", {"type": int, "default": 2000}),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list cooling curve samples",
        ("--heat", _EMPTY),
        ("--status", {"choices": specs.CURVE_SAMPLE_STATUSES}),
    ),
    ("show", "show a sample with points", "code"),
    (
        "point",
        "record one temperature point",
        ("--code", _REQ),
        ("--sample", _REQ),
        ("--elapsed-s", {"type": int, "required": True}),
        ("--temp-c", {"type": int, "required": True}),
    ),
    ("analyse", "derive liquidus and window verdict", "code"),
    ("report", "thermal analysis report"),
)


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        thermal.create_sample(
            s,
            c.actor,
            a.code,
            sampled_on=a.sampled_on or None,
            heat_code=a.heat or None,
            alloy_code=a.alloy,
            cup_kind=a.cup,
            liquidus_min_c=a.liquidus_min_c,
            liquidus_max_c=a.liquidus_max_c,
            notes=a.notes,
        )
    )


def _analyse(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = thermal.analyse_sample(s, c.actor, a.code)
    return result, 0 if result["verdict"] == "in_window" else 1


_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok({"samples": thermal.list_samples(s, a.heat or None, a.status)}),
    "show": lambda s, c, a: ok(thermal.get_sample(s, a.code)),
    "point": lambda s, c, a: ok(
        thermal.record_point(s, c.actor, a.code, a.sample, a.elapsed_s, a.temp_c)
    ),
    "analyse": _analyse,
    "report": lambda s, c, a: ok(thermal.thermal_report(s)),
}

register = group_register(
    "thermal", "thermal analysis curves", "thermal_command", _COMMANDS, _ACTIONS
)
