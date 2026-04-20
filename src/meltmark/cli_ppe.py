"""PPE commands: stock, issue, return and the replacement
report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import ppe, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group

group = Group("ppe", "personal protective equipment")

group.calling(
    "create",
    "register a PPE item into stock",
    ppe.create_item,
    ("--code", _REQ),
    ("--kind", {"required": True, "choices": specs.PPE_KINDS}),
    ("--replacement-days", _REQ_INT),
    ("--size", _EMPTY),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    fields=("code", "kind", "replacement_days"),
    kwargs=("size", "cost_cents", "notes"),
)
group.listing(
    "list",
    "list PPE items, optionally by status",
    "items",
    ppe.list_items,
    ("--status", {"choices": specs.PPE_STATUSES}),
    filters=("status",),
)
group.showing("show", "show one item with its issues", ppe.get_item)
group.calling(
    "issue",
    "issue a stocked item to a person",
    ppe.issue_item,
    ("--code", _REQ),
    ("--item", _REQ),
    ("--employee", _REQ),
    ("--issued-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "item", "employee"),
    kwargs=("notes",),
    optional=("issued_on",),
)
group.calling(
    "return",
    "return an issued item with its condition",
    ppe.return_item,
    "code",
    ("--condition", {"choices": specs.PPE_CONDITIONS, "default": "good"}),
    ("--returned-on", _EMPTY),
    fields=("code",),
    kwargs=("condition",),
    optional=("returned_on",),
)
group.reporting(
    "report",
    "stock census, gaps and replacement-due kit",
    ppe.report,
    "replacement_due",
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the PPE command group."""
    return group.register(sub)
