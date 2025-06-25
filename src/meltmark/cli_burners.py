"""Burner commands: registration, flue readings, safeguard
safety tests and the burner report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import burners, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_BURNER_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "register a burner with its combustion window",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--kind", {"required": True, "choices": specs.BURNER_KINDS}),
        ("--rated-kw-milli", {"required": True, "type": int}),
        ("--furnace", _EMPTY),
        ("--oxygen-min-bp", {"type": int, "default": 100}),
        ("--oxygen-max-bp", {"type": int, "default": 400}),
        ("--co-max-ppm", {"type": int, "default": 100}),
        ("--safety-test-interval-days", {"type": int, "default": 90}),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list burners",
        ("--kind", {"choices": specs.BURNER_KINDS}),
        ("--status", {"choices": specs.BURNER_STATUSES}),
    ),
    ("show", "show a burner with readings and safety tests", "code"),
    (
        "status",
        "move a burner to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.BURNER_STATUSES}),
    ),
    (
        "flue-record",
        "record a flue-gas reading; verdict derived",
        ("--code", _REQ),
        ("--burner", _REQ),
        ("--oxygen-bp", {"required": True, "type": int}),
        ("--co-ppm", {"type": int, "default": 0}),
        ("--flue-temp-c", {"type": int, "default": 0}),
        ("--read-on", _EMPTY),
    ),
    (
        "safety-test",
        "record a flame-safeguard safety test",
        ("--code", _REQ),
        ("--burner", _REQ),
        ("--kind", {"required": True, "choices": specs.SAFETY_TEST_KINDS}),
        ("--result", {"required": True, "choices": specs.SAFETY_TEST_RESULTS}),
        ("--tested-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "burner report: flagged flue and overdue safeguards", ("--as-of", _EMPTY)),
)


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        burners.create_burner(
            s,
            c.actor,
            a.code,
            a.name,
            a.kind,
            a.rated_kw_milli,
            furnace_code=a.furnace,
            oxygen_min_bp=a.oxygen_min_bp,
            oxygen_max_bp=a.oxygen_max_bp,
            co_max_ppm=a.co_max_ppm,
            safety_test_interval_days=a.safety_test_interval_days,
            notes=a.notes,
        )
    )


def _flue_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = burners.record_flue_reading(
        s,
        c.actor,
        a.code,
        a.burner,
        a.oxygen_bp,
        co_ppm=a.co_ppm,
        flue_temp_c=a.flue_temp_c,
        read_on=a.read_on or None,
    )
    verdict = result["recorded_reading"]["verdict"]
    return result, 1 if verdict in ("unsafe", "inefficient") else 0


def _safety_test(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = burners.record_safety_test(
        s,
        c.actor,
        a.code,
        a.burner,
        a.kind,
        a.result,
        tested_on=a.tested_on or None,
        notes=a.notes,
    )
    return result, 1 if a.result == "fail" else 0


_BURNER_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok({"burners": burners.list_burners(s, a.kind, a.status)}),
    "show": lambda s, c, a: ok(burners.get_burner(s, a.code)),
    "status": lambda s, c, a: ok(burners.set_burner_status(s, c.actor, a.code, a.status)),
    "flue-record": _flue_record,
    "safety-test": _safety_test,
    "report": lambda s, c, a: ok(burners.burner_report(s, a.as_of or None)),
}

register = group_register(
    "burner", "burners and gas trains", "burner_command", _BURNER_COMMANDS, _BURNER_ACTIONS
)
