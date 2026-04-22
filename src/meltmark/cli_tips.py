"""Thermocouple-tip commands: stock, readings and the
suspect-batch report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, tips
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group

group = Group("tips", "thermocouple tips")

group.calling(
    "create",
    "register a thermocouple tip",
    tips.create_tip,
    ("--code", _REQ),
    ("--tip-type", {"required": True, "choices": specs.TIP_TYPES}),
    ("--batch", _EMPTY),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    fields=("code", "tip_type"),
    kwargs=("batch", "cost_cents", "notes"),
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
group.calling(
    "reading",
    "consume a tip on a heat reading",
    tips.record_reading,
    ("--code", _REQ),
    ("--tip", _REQ),
    ("--heat", _REQ),
    ("--reading-c", _REQ_INT),
    ("--verdict", {"required": True, "choices": specs.TIP_VERDICTS}),
    ("--read-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "tip", "heat", "reading_c", "verdict"),
    kwargs=("notes",),
    optional=("read_on",),
    bad_field="verdict",
    bad_values=("open_circuit", "wild", "slow"),
)
group.reporting("report", "verdict mix and suspect batches", tips.report, "suspect_batches")


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the tips command group."""
    return group.register(sub)
