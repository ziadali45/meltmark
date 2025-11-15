"""Core-shooter commands: machines, production shots, amine
scrubber readings and the yield and scrubber-health report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import core_shooter, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_COMMANDS: tuple[Command, ...] = (
    (
        "machine-create",
        "register a core shooter with its scrubber amine limit",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--kind", {"choices": specs.SHOOTER_KINDS, "default": "cold_box"}),
        ("--amine-limit-milli-ppm", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "machine-list",
        "list core shooters with yield and scrubber verdict",
        ("--kind", {"choices": specs.SHOOTER_KINDS}),
        ("--status", {"choices": specs.SHOOTER_STATUSES}),
    ),
    ("machine-show", "show one shooter with shots and readings", "code"),
    (
        "machine-status",
        "move a shooter to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.SHOOTER_STATUSES}),
    ),
    (
        "shot-record",
        "record one production shot with good and scrap cores",
        ("--code", _REQ),
        ("--shooter", _REQ),
        ("--core-box", _REQ),
        ("--sand-kg", {"required": True, "type": int}),
        ("--good-cores", {"required": True, "type": int}),
        ("--part", _EMPTY),
        ("--amine-ml", {"type": int, "default": 0}),
        ("--cure-seconds", {"type": int, "default": 0}),
        ("--scrap-cores", {"type": int, "default": 0}),
        ("--shot-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "reading-record",
        "record a scrubber reading; exit 1 on fail",
        ("--code", _REQ),
        ("--shooter", _REQ),
        ("--amine-milli-ppm", {"required": True, "type": int}),
        ("--read-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "yield, amine use and scrubber health by machine"),
)


def _reading_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    shooter = core_shooter.record_reading(
        s,
        c.actor,
        a.code,
        a.shooter,
        a.amine_milli_ppm,
        read_on=a.read_on or None,
        notes=a.notes,
    )
    return shooter, 1 if shooter["latest_verdict"] == "fail" else 0


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = core_shooter.report(s)
    bad = report["failing_scrubbers"] or report["low_yield"]
    return report, 1 if bad else 0


_ACTIONS: Actions = {
    "machine-create": lambda s, c, a: ok(
        core_shooter.create_shooter(
            s,
            c.actor,
            a.code,
            a.name,
            kind=a.kind,
            amine_limit_milli_ppm=a.amine_limit_milli_ppm,
            notes=a.notes,
        )
    ),
    "machine-list": lambda s, c, a: ok(
        {"shooters": core_shooter.list_shooters(s, a.kind, a.status)}
    ),
    "machine-show": lambda s, c, a: ok(core_shooter.get_shooter(s, a.code)),
    "machine-status": lambda s, c, a: ok(
        core_shooter.set_shooter_status(s, c.actor, a.code, a.status)
    ),
    "shot-record": lambda s, c, a: ok(
        core_shooter.record_shot(
            s,
            c.actor,
            a.code,
            a.shooter,
            a.core_box,
            a.sand_kg,
            a.good_cores,
            part_number=a.part,
            amine_ml=a.amine_ml,
            cure_seconds=a.cure_seconds,
            scrap_cores=a.scrap_cores,
            shot_on=a.shot_on or None,
            notes=a.notes,
        )
    ),
    "reading-record": _reading_record,
    "report": _report,
}


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the core-shooter command group."""
    return group_register(
        "core-shooter", "core shooters and scrubbers", "core_shooter_command", _COMMANDS, _ACTIONS
    )(sub)
