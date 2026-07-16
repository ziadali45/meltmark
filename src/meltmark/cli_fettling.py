"""Fettling-cell commands: registration, wheel checks, shift
output and the fettling report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import fettling, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import QUANTITY_ARG as _QUANTITY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_FETTLING_COMMANDS: tuple[Command, ...] = (
    (
        "cell-create",
        "register a fettling cell with wheel and extraction floors",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--wheel-kind", {"required": True, "choices": specs.WHEEL_KINDS}),
        ("--wheel-diameter-min-mm", {"required": True, "type": int}),
        ("--extraction-min-milli-ms", {"type": int, "default": 500}),
        ("--notes", _EMPTY),
    ),
    (
        "cell-list",
        "list fettling cells",
        ("--wheel-kind", {"choices": specs.WHEEL_KINDS}),
        ("--status", {"choices": specs.FETTLING_CELL_STATUSES}),
    ),
    ("cell-show", "show a cell with checks and shifts", "code"),
    (
        "cell-status",
        "move a cell to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.FETTLING_CELL_STATUSES}),
    ),
    (
        "check-record",
        "record a wheel and extraction check",
        ("--code", _REQ),
        ("--cell", _REQ),
        ("--wheel-diameter-mm", {"required": True, "type": int}),
        ("--extraction-milli-ms", {"type": int, "default": 0}),
        ("--checked-on", _EMPTY),
    ),
    (
        "shift-record",
        "record fettling shift output",
        ("--code", _REQ),
        ("--cell", _REQ),
        ("--part", _REQ),
        _QUANTITY,
        ("--minutes", {"required": True, "type": int}),
        ("--worked-on", _EMPTY),
    ),
    ("report", "fettling report"),
)


def _cell_create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        fettling.register_cell(
            s,
            c.actor,
            a.code,
            a.name,
            a.wheel_kind,
            a.wheel_diameter_min_mm,
            extraction_min_milli_ms=a.extraction_min_milli_ms,
            notes=a.notes,
        )
    )


def _check_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = fettling.record_check(
        s,
        c.actor,
        a.code,
        a.cell,
        a.wheel_diameter_mm,
        extraction_milli_ms=a.extraction_milli_ms,
        checked_on=a.checked_on or None,
    )
    return result, 1 if result["recorded_check"]["result"] == "fail" else 0


def _shift_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        fettling.record_shift(
            s,
            c.actor,
            a.code,
            a.cell,
            a.part,
            a.quantity,
            a.minutes,
            worked_on=a.worked_on or None,
        )
    )


_FETTLING_ACTIONS: Actions = {
    "cell-create": _cell_create,
    "cell-list": lambda s, c, a: ok({"cells": fettling.cells(s, a.wheel_kind, a.status)}),
    "cell-show": lambda s, c, a: ok(fettling.cell(s, a.code)),
    "cell-status": lambda s, c, a: ok(fettling.set_cell_status(s, c.actor, a.code, a.status)),
    "check-record": _check_record,
    "shift-record": _shift_record,
    "report": lambda s, c, a: ok(fettling.fettling_report(s)),
}

register = group_register(
    "fettling", "fettling cells", "fettling_command", _FETTLING_COMMANDS, _FETTLING_ACTIONS
)
