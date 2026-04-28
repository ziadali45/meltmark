"""Wax-room commands: injectors, wax batches, injection runs
and the yield and ash report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, wax_room
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group

group = Group("wax-room", "wax injectors and batches")

group.calling(
    "injector-create",
    "register a wax injector with its temperature window",
    wax_room.create_injector,
    ("--code", _REQ),
    ("--name", _REQ),
    ("--temp-min-c", {"type": int, "default": 0}),
    ("--temp-max-c", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    fields=("code", "name"),
    kwargs=("temp_min_c", "temp_max_c", "notes"),
)
group.listing(
    "injector-list",
    "list injectors with pattern yield",
    "injectors",
    wax_room.list_injectors,
    ("--status", {"choices": specs.INJECTOR_STATUSES}),
    filters=("status",),
)
group.showing("injector-show", "show one injector with its injections", wax_room.get_injector)
group.status(
    "injector-status",
    "move an injector to a new status",
    wax_room.set_injector_status,
    specs.INJECTOR_STATUSES,
)
group.calling(
    "batch-create",
    "receive one wax batch with its ash content",
    wax_room.create_batch,
    ("--code", _REQ),
    ("--kg", _REQ_INT),
    ("--kind", {"choices": specs.WAX_KINDS, "default": "virgin"}),
    ("--ash-bp", {"type": int, "default": 0}),
    ("--received-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "kg"),
    kwargs=("kind", "ash_bp", "notes"),
    optional=("received_on",),
)
group.listing(
    "batch-list",
    "list wax batches",
    "batches",
    wax_room.list_batches,
    ("--kind", {"choices": specs.WAX_KINDS}),
    ("--status", {"choices": specs.WAX_BATCH_STATUSES}),
    filters=("kind", "status"),
)
group.status(
    "batch-status",
    "move a wax batch to a new status",
    wax_room.set_batch_status,
    specs.WAX_BATCH_STATUSES,
)
group.calling(
    "injection-record",
    "record one injection run inside the temperature window",
    wax_room.record_injection,
    ("--code", _REQ),
    ("--injector", _REQ),
    ("--batch", _REQ),
    ("--temp-c", _REQ_INT),
    ("--good-patterns", _REQ_INT),
    ("--part", _EMPTY),
    ("--scrap-patterns", {"type": int, "default": 0}),
    ("--wax-kg", {"type": int, "default": 0}),
    ("--injected-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "injector", "batch", "temp_c", "good_patterns"),
    kwargs=("scrap_patterns", "wax_kg", "notes"),
    optional=("injected_on",),
    renames={"part": "part_number"},
)


def _report(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    report = wax_room.report(s, ash_limit_bp=a.ash_limit_bp)
    bad = report["high_ash_batches"] or report["low_yield"] or report["quarantined"]
    return report, 1 if bad else 0


group.add(
    "report",
    "pattern yield, wax stock and high-ash batches",
    ("--ash-limit-bp", {"type": int, "default": 50}),
    action=_report,
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the wax-room command group."""
    return group.register(sub)
