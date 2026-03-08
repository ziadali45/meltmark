"""Stopper-rod commands: stock, heat service and the
replacement report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import rods, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("rods", "ladle stopper rods")

group.add(
    "create",
    "register a stopper rod",
    ("--code", _REQ),
    ("--material", {"required": True, "choices": specs.ROD_MATERIALS}),
    ("--rated-heats", _REQ_INT),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        rods.create_rod(
            s,
            c.actor,
            a.code,
            a.material,
            a.rated_heats,
            cost_cents=a.cost_cents,
            notes=a.notes,
        )
    ),
)
group.listing(
    "list",
    "list rods, optionally by status",
    "rods",
    rods.list_rods,
    ("--status", {"choices": specs.ROD_STATUSES}),
    filters=("status",),
)
group.showing("show", "show one rod with heats served", rods.get_rod)


def _heat(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = rods.record_heat(
        s,
        c.actor,
        a.code,
        a.rod,
        a.heat,
        a.verdict,
        used_on=a.used_on or None,
        notes=a.notes,
    )
    return payload, 1 if a.verdict in ("cracked", "failed") else 0


group.add(
    "heat",
    "record one heat served by a rod",
    ("--code", _REQ),
    ("--rod", _REQ),
    ("--heat", _REQ),
    ("--verdict", {"required": True, "choices": specs.ROD_VERDICTS}),
    ("--used-on", _EMPTY),
    ("--notes", _EMPTY),
    action=_heat,
)
group.reporting("report", "census and replacement-due rods", rods.report, "replacement_due")


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the rods command group."""
    return group.register(sub)
