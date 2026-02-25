"""Thermocouple-tip commands: stock, readings and the
suspect-batch report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, tips
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("tips", "thermocouple tips")

group.add(
    "create",
    "register a thermocouple tip",
    ("--code", _REQ),
    ("--tip-type", {"required": True, "choices": specs.TIP_TYPES}),
    ("--batch", _EMPTY),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        tips.create_tip(
            s,
            c.actor,
            a.code,
            a.tip_type,
            batch=a.batch,
            cost_cents=a.cost_cents,
            notes=a.notes,
        )
    ),
)
group.listing(
    "list",
    "list tips, optionally by status",
    "tips",
    tips.list_tips,
    ("--status", {"choices": specs.TIP_STATUSES}),
    filters=("status",),
)
group.showing("show", "show one tip with its reading", tips.get_tip)


def _reading(s: Any, c: Any, a: argparse.Namespace) -> tuple[Any, int]:
    payload = tips.record_reading(
        s,
        c.actor,
        a.code,
        a.tip,
        a.heat,
        a.reading_c,
        a.verdict,
        read_on=a.read_on or None,
        notes=a.notes,
    )
    return payload, 1 if a.verdict != "good" else 0


group.add(
    "reading",
    "consume a tip on a heat reading",
    ("--code", _REQ),
    ("--tip", _REQ),
    ("--heat", _REQ),
    ("--reading-c", _REQ_INT),
    ("--verdict", {"required": True, "choices": specs.TIP_VERDICTS}),
    ("--read-on", _EMPTY),
    ("--notes", _EMPTY),
    action=_reading,
)
group.reporting("report", "verdict mix and suspect batches", tips.report, "suspect_batches")


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the tips command group."""
    return group.register(sub)
