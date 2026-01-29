"""Ceramic filter commands: stock, issue, single-pour use
and the verdict report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import filters, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group, ok

group = Group("filters", "ceramic foam filters")

group.add(
    "create",
    "register a ceramic filter into stock",
    ("--code", _REQ),
    ("--material", {"required": True, "choices": specs.FILTER_MATERIALS}),
    ("--pore-ppi", _REQ_INT),
    ("--size-mm", _REQ_INT),
    ("--batch", _EMPTY),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        filters.create_filter(
            s,
            c.actor,
            a.code,
            a.material,
            a.pore_ppi,
            a.size_mm,
            batch=a.batch,
            cost_cents=a.cost_cents,
            notes=a.notes,
        )
    ),
)
group.listing(
    "list",
    "list filters, optionally by status",
    "filters",
    filters.list_filters,
    ("--status", {"choices": specs.FILTER_STATUSES}),
    filters=("status",),
)
group.showing("show", "show one filter with its pour", filters.get_filter)
group.status(
    "status", "move a filter between statuses", filters.set_filter_status, specs.FILTER_STATUSES
)
group.add(
    "use-record",
    "record a filter's single pour",
    ("--code", _REQ),
    ("--filter", _REQ),
    ("--heat", _REQ),
    ("--metal-kg", _REQ_INT),
    ("--verdict", {"required": True, "choices": specs.FILTER_VERDICTS}),
    ("--used-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        filters.record_use(
            s,
            c.actor,
            a.code,
            a.filter,
            a.heat,
            a.metal_kg,
            a.verdict,
            used_on=a.used_on or None,
            notes=a.notes,
        )
    ),
)
group.reporting(
    "report",
    "stock census, verdict mix and problem batches",
    filters.report,
    "problem_batches",
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the filters command group."""
    return group.register(sub)
