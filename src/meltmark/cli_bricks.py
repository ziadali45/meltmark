"""Refractory brick-store commands: receive, dry, issue and the
stock and reorder report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import bricks, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_COMMANDS: tuple[Command, ...] = (
    (
        "receive",
        "receive a batch of refractory bricks into store",
        ("--code", _REQ),
        ("--kind", {"required": True, "choices": specs.BRICK_KINDS}),
        ("--quantity", {"required": True, "type": int}),
        ("--shape", _EMPTY),
        ("--reorder-level", {"type": int, "default": 0}),
        ("--received-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list batches with stock",
        ("--kind", {"choices": specs.BRICK_KINDS}),
    ),
    ("show", "show one batch with its issues", "code"),
    ("dry", "record drying so the batch may be issued", "code", ("--dried-on", _EMPTY)),
    (
        "issue",
        "issue dried bricks to a lining job within stock",
        ("--code", _REQ),
        ("--batch", _REQ),
        ("--quantity", {"required": True, "type": int}),
        ("--job", _EMPTY),
        ("--issued-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "stock by kind, undried batches and reorder alerts"),
)


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = bricks.report(s)
    return report, 1 if report["below_reorder"] or report["undried"] else 0


_ACTIONS: Actions = {
    "receive": lambda s, c, a: ok(
        bricks.receive_batch(
            s,
            c.actor,
            a.code,
            a.kind,
            a.quantity,
            shape=a.shape,
            reorder_level=a.reorder_level,
            received_on=a.received_on or None,
            notes=a.notes,
        )
    ),
    "list": lambda s, c, a: ok({"batches": bricks.list_batches(s, a.kind)}),
    "show": lambda s, c, a: ok(bricks.get_batch(s, a.code)),
    "dry": lambda s, c, a: ok(bricks.dry_batch(s, c.actor, a.code, dried_on=a.dried_on or None)),
    "issue": lambda s, c, a: ok(
        bricks.issue_bricks(
            s,
            c.actor,
            a.code,
            a.batch,
            a.quantity,
            job_code=a.job,
            issued_on=a.issued_on or None,
            notes=a.notes,
        )
    ),
    "report": _report,
}


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the brick-store command group."""
    return group_register(
        "bricks", "refractory brick store", "bricks_command", _COMMANDS, _ACTIONS
    )(sub)
