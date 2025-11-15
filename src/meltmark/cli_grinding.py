"""Grinding-wheel commands: register, ring test, mount, dress
and the attention report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import grinding, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_COMMANDS: tuple[Command, ...] = (
    (
        "wheel-create",
        "register a grinding wheel at its new diameter",
        ("--code", _REQ),
        ("--kind", {"required": True, "choices": specs.GRIND_WHEEL_KINDS}),
        ("--diameter-mm", {"required": True, "type": int}),
        ("--discard-mm", {"type": int, "default": 0}),
        ("--max-rpm", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "wheel-list",
        "list wheels with wear left",
        ("--status", {"choices": specs.GRIND_WHEEL_STATUSES}),
    ),
    ("wheel-show", "show one wheel with its events", "code"),
    (
        "wheel-status",
        "move a wheel to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.GRIND_WHEEL_STATUSES}),
    ),
    (
        "ring-test",
        "record a ring test; failure quarantines the wheel",
        ("--code", _REQ),
        ("--wheel", _REQ),
        ("--verdict", {"required": True, "choices": specs.RING_TEST_VERDICTS}),
        ("--event-on", _EMPTY),
    ),
    (
        "mount",
        "mount a ring-tested wheel above its discard diameter",
        ("--code", _REQ),
        ("--wheel", _REQ),
        ("--machine", _REQ),
        ("--event-on", _EMPTY),
    ),
    (
        "dress",
        "dress or measure the wheel down to a new diameter",
        ("--code", _REQ),
        ("--wheel", _REQ),
        ("--diameter-mm", {"required": True, "type": int}),
        ("--event-on", _EMPTY),
    ),
    ("report", "untested, quarantined and near-discard wheels"),
)


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = grinding.report(s)
    bad = report["untested"] or report["quarantined"] or report["near_discard"]
    return report, 1 if bad else 0


_ACTIONS: Actions = {
    "wheel-create": lambda s, c, a: ok(
        grinding.create_wheel(
            s,
            c.actor,
            a.code,
            a.kind,
            a.diameter_mm,
            discard_mm=a.discard_mm,
            max_rpm=a.max_rpm,
            notes=a.notes,
        )
    ),
    "wheel-list": lambda s, c, a: ok({"wheels": grinding.list_wheels(s, a.status)}),
    "wheel-show": lambda s, c, a: ok(grinding.get_wheel(s, a.code)),
    "wheel-status": lambda s, c, a: ok(grinding.set_wheel_status(s, c.actor, a.code, a.status)),
    "ring-test": lambda s, c, a: ok(
        grinding.ring_test(s, c.actor, a.code, a.wheel, a.verdict, event_on=a.event_on or None)
    ),
    "mount": lambda s, c, a: ok(
        grinding.mount(s, c.actor, a.code, a.wheel, a.machine, event_on=a.event_on or None)
    ),
    "dress": lambda s, c, a: ok(
        grinding.dress(s, c.actor, a.code, a.wheel, a.diameter_mm, event_on=a.event_on or None)
    ),
    "report": _report,
}


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the grinding command group."""
    return group_register("grinding", "grinding wheels", "grinding_command", _COMMANDS, _ACTIONS)(
        sub
    )
