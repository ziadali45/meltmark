"""Induction-coil commands: registration, insulation tests,
repairs and the health report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import coils, specs
from meltmark.cli_common import COST_CENTS_ARG as _COST_CENTS
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_COIL_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "register an induction coil with health limits",
        ("--code", _REQ),
        ("--furnace", _REQ),
        ("--turns", {"required": True, "type": int}),
        ("--rated-kw-milli", {"required": True, "type": int}),
        ("--insulation-min-megaohm-milli", {"type": int, "default": 1000}),
        ("--outlet-temp-max-c", {"type": int, "default": 60}),
        ("--test-interval-days", {"type": int, "default": 30}),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list induction coils",
        ("--furnace", _EMPTY),
        ("--status", {"choices": specs.COIL_STATUSES}),
    ),
    ("show", "show a coil with tests and repairs", "code"),
    (
        "status",
        "move a coil to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.COIL_STATUSES}),
    ),
    (
        "test-record",
        "record an insulation and cooling test",
        ("--code", _REQ),
        ("--coil", _REQ),
        ("--insulation-megaohm-milli", {"required": True, "type": int}),
        ("--outlet-temp-c", {"type": int, "default": 0}),
        ("--inlet-temp-c", {"type": int, "default": 0}),
        ("--tested-on", _EMPTY),
    ),
    (
        "repair-record",
        "record a coil repair",
        ("--code", _REQ),
        ("--coil", _REQ),
        ("--description", _REQ),
        ("--repaired-on", _EMPTY),
        _COST_CENTS,
        ("--downtime-minutes", {"type": int, "default": 0}),
    ),
    ("report", "coil health report", ("--as-of", _EMPTY)),
)


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        coils.register_coil(
            s,
            c.actor,
            a.code,
            a.furnace,
            a.turns,
            a.rated_kw_milli,
            insulation_min_megaohm_milli=a.insulation_min_megaohm_milli,
            outlet_temp_max_c=a.outlet_temp_max_c,
            test_interval_days=a.test_interval_days,
            notes=a.notes,
        )
    )


def _test_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = coils.record_test(
        s,
        c.actor,
        a.code,
        a.coil,
        a.insulation_megaohm_milli,
        outlet_temp_c=a.outlet_temp_c,
        inlet_temp_c=a.inlet_temp_c,
        tested_on=a.tested_on or None,
    )
    return result, 1 if result["recorded_test"]["verdict"] == "action_required" else 0


def _repair_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        coils.record_repair(
            s,
            c.actor,
            a.code,
            a.coil,
            a.description,
            repaired_on=a.repaired_on or None,
            cost_cents=a.cost_cents,
            downtime_minutes=a.downtime_minutes,
        )
    )


_COIL_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok({"coils": coils.coils(s, a.furnace or None, a.status)}),
    "show": lambda s, c, a: ok(coils.coil(s, a.code)),
    "status": lambda s, c, a: ok(coils.set_coil_status(s, c.actor, a.code, a.status)),
    "test-record": _test_record,
    "repair-record": _repair_record,
    "report": lambda s, c, a: ok(coils.coil_report(s, a.as_of or None)),
}

register = group_register("coil", "induction coils", "coil_command", _COIL_COMMANDS, _COIL_ACTIONS)
