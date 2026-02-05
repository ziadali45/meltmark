"""PPE commands: stock, issue, return and the replacement
report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import ppe, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("ppe", "personal protective equipment")

group.add(
    "create",
    "register a PPE item into stock",
    ("--code", _REQ),
    ("--kind", {"required": True, "choices": specs.PPE_KINDS}),
    ("--replacement-days", _REQ_INT),
    ("--size", _EMPTY),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        ppe.create_item(
            s,
            c.actor,
            a.code,
            a.kind,
            a.replacement_days,
            size=a.size,
            cost_cents=a.cost_cents,
            notes=a.notes,
        )
    ),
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
group.add(
    "issue",
    "issue a stocked item to a person",
    ("--code", _REQ),
    ("--item", _REQ),
    ("--employee", _REQ),
    ("--issued-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        ppe.issue_item(
            s,
            c.actor,
            a.code,
            a.item,
            a.employee,
            issued_on=a.issued_on or None,
            notes=a.notes,
        )
    ),
)
group.add(
    "return",
    "return an issued item with its condition",
    "code",
    ("--condition", {"choices": specs.PPE_CONDITIONS, "default": "good"}),
    ("--returned-on", _EMPTY),
    action=lambda s, c, a: ok(
        ppe.return_item(
            s,
            c.actor,
            a.code,
            condition=a.condition,
            returned_on=a.returned_on or None,
        )
    ),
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
