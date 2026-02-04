"""Wax-room commands: injectors, wax batches, injection runs
and the yield and ash report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, wax_room
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("wax-room", "wax injectors and batches")

group.add(
    "injector-create",
    "register a wax injector with its temperature window",
    ("--code", _REQ),
    ("--name", _REQ),
    ("--temp-min-c", {"type": int, "default": 0}),
    ("--temp-max-c", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        wax_room.create_injector(
            s,
            c.actor,
            a.code,
            a.name,
            temp_min_c=a.temp_min_c,
            temp_max_c=a.temp_max_c,
            notes=a.notes,
        )
    ),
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
group.add(
    "batch-create",
    "receive one wax batch with its ash content",
    ("--code", _REQ),
    ("--kg", _REQ_INT),
    ("--kind", {"choices": specs.WAX_KINDS, "default": "virgin"}),
    ("--ash-bp", {"type": int, "default": 0}),
    ("--received-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        wax_room.create_batch(
            s,
            c.actor,
            a.code,
            a.kg,
            kind=a.kind,
            ash_bp=a.ash_bp,
            received_on=a.received_on or None,
            notes=a.notes,
        )
    ),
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
group.add(
    "injection-record",
    "record one injection run inside the temperature window",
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
    action=lambda s, c, a: ok(
        wax_room.record_injection(
            s,
            c.actor,
            a.code,
            a.injector,
            a.batch,
            a.temp_c,
            a.good_patterns,
            part_number=a.part,
            scrap_patterns=a.scrap_patterns,
            wax_kg=a.wax_kg,
            injected_on=a.injected_on or None,
            notes=a.notes,
        )
    ),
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
