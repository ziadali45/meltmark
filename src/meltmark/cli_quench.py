"""Quench commands: tanks, bath tests, quench loads and the
overdue-test report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import quench, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_QUENCH_COMMANDS: tuple[Command, ...] = (
    (
        "tank-create",
        "register a quench tank with bath limits",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--medium", {"required": True, "choices": specs.QUENCH_MEDIA}),
        ("--volume-litres", {"required": True, "type": int}),
        ("--temp-min-c", {"type": int, "default": 40}),
        ("--temp-max-c", {"type": int, "default": 80}),
        ("--concentration-min-bp", {"type": int, "default": 0}),
        ("--concentration-max-bp", {"type": int, "default": 10000}),
        ("--agitation-min-litres-min", {"type": int, "default": 0}),
        ("--test-interval-days", {"type": int, "default": 7}),
        ("--notes", _EMPTY),
    ),
    (
        "tank-list",
        "list quench tanks",
        ("--medium", {"choices": specs.QUENCH_MEDIA}),
        ("--status", {"choices": specs.QUENCH_TANK_STATUSES}),
    ),
    ("tank-show", "show a tank with tests and loads", "code"),
    (
        "tank-status",
        "move a tank to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.QUENCH_TANK_STATUSES}),
    ),
    (
        "test-record",
        "record a bath test; verdict derived",
        ("--code", _REQ),
        ("--tank", _REQ),
        ("--temp-c", {"required": True, "type": int}),
        ("--concentration-bp", {"type": int, "default": 0}),
        ("--agitation-litres-min", {"type": int, "default": 0}),
        ("--tested-on", _EMPTY),
    ),
    (
        "load-record",
        "record a quench load with derived density",
        ("--code", _REQ),
        ("--tank", _REQ),
        ("--part", _REQ),
        ("--mass-kg", {"required": True, "type": int}),
        ("--entry-temp-c", {"required": True, "type": int}),
        ("--loaded-on", _EMPTY),
        ("--bath-temp-after-c", {"type": int}),
        ("--notes", _EMPTY),
    ),
    ("report", "quench report: action verdicts and overdue tests", ("--as-of", _EMPTY)),
)


def _tank_create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        quench.create_tank(
            s,
            c.actor,
            a.code,
            a.name,
            a.medium,
            a.volume_litres,
            temp_min_c=a.temp_min_c,
            temp_max_c=a.temp_max_c,
            concentration_min_bp=a.concentration_min_bp,
            concentration_max_bp=a.concentration_max_bp,
            agitation_min_litres_min=a.agitation_min_litres_min,
            test_interval_days=a.test_interval_days,
            notes=a.notes,
        )
    )


def _test_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = quench.record_test(
        s,
        c.actor,
        a.code,
        a.tank,
        a.temp_c,
        concentration_bp=a.concentration_bp,
        agitation_litres_min=a.agitation_litres_min,
        tested_on=a.tested_on or None,
    )
    return result, 1 if result["recorded_test"]["verdict"] == "action_required" else 0


def _load_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = quench.record_load(
        s,
        c.actor,
        a.code,
        a.tank,
        a.part,
        a.mass_kg,
        a.entry_temp_c,
        loaded_on=a.loaded_on or None,
        bath_temp_after_c=a.bath_temp_after_c,
        notes=a.notes,
    )
    return result, 1 if result["recorded_load"]["overloaded"] else 0


_QUENCH_ACTIONS: Actions = {
    "tank-create": _tank_create,
    "tank-list": lambda s, c, a: ok({"tanks": quench.list_tanks(s, a.medium, a.status)}),
    "tank-show": lambda s, c, a: ok(quench.get_tank(s, a.code)),
    "tank-status": lambda s, c, a: ok(quench.set_tank_status(s, c.actor, a.code, a.status)),
    "test-record": _test_record,
    "load-record": _load_record,
    "report": lambda s, c, a: ok(quench.quench_report(s, a.as_of or None)),
}

register = group_register(
    "quench", "quench systems", "quench_command", _QUENCH_COMMANDS, _QUENCH_ACTIONS
)
