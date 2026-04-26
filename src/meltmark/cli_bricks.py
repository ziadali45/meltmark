"""Refractory brick-store commands: receive, dry, issue and the
stock and reorder report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import bricks, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Group

group = Group("bricks", "refractory brick store")

group.calling(
    "receive",
    "receive a batch of refractory bricks into store",
    bricks.receive_batch,
    ("--code", _REQ),
    ("--kind", {"required": True, "choices": specs.BRICK_KINDS}),
    ("--quantity", {"required": True, "type": int}),
    ("--shape", _EMPTY),
    ("--reorder-level", {"type": int, "default": 0}),
    ("--received-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "kind", "quantity"),
    kwargs=("shape", "reorder_level", "notes"),
    optional=("received_on",),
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
group.calling(
    "dry",
    "record drying so the batch may be issued",
    bricks.dry_batch,
    "code",
    ("--dried-on", _EMPTY),
    fields=("code",),
    optional=("dried_on",),
)
group.calling(
    "issue",
    "issue dried bricks to a lining job within stock",
    bricks.issue_bricks,
    ("--code", _REQ),
    ("--batch", _REQ),
    ("--quantity", {"required": True, "type": int}),
    ("--job", _EMPTY),
    ("--issued-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "batch", "quantity"),
    kwargs=("notes",),
    optional=("issued_on",),
    renames={"job": "job_code"},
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
