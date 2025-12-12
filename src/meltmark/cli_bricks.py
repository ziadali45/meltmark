"""Refractory brick-store commands: receive, dry, issue and the
stock and reorder report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import bricks, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Group, ok

group = Group("bricks", "refractory brick store")

group.add(
    "receive",
    "receive a batch of refractory bricks into store",
    ("--code", _REQ),
    ("--kind", {"required": True, "choices": specs.BRICK_KINDS}),
    ("--quantity", {"required": True, "type": int}),
    ("--shape", _EMPTY),
    ("--reorder-level", {"type": int, "default": 0}),
    ("--received-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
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
)
group.listing(
    "list",
    "list batches with stock",
    "batches",
    bricks.list_batches,
    ("--kind", {"choices": specs.BRICK_KINDS}),
    filters=("kind",),
)
group.showing("show", "show one batch with its issues", bricks.get_batch)
group.add(
    "dry",
    "record drying so the batch may be issued",
    "code",
    ("--dried-on", _EMPTY),
    action=lambda s, c, a: ok(bricks.dry_batch(s, c.actor, a.code, dried_on=a.dried_on or None)),
)
group.add(
    "issue",
    "issue dried bricks to a lining job within stock",
    ("--code", _REQ),
    ("--batch", _REQ),
    ("--quantity", {"required": True, "type": int}),
    ("--job", _EMPTY),
    ("--issued-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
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
)
group.reporting(
    "report",
    "stock by kind, undried batches and reorder alerts",
    bricks.report,
    "below_reorder",
    "undried",
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the brick-store command group."""
    return group.register(sub)
