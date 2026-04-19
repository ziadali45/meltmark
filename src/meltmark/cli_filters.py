"""Ceramic filter commands: stock, issue, single-pour use
and the verdict report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import filters, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import REQUIRED_INT as _REQ_INT
from meltmark.cli_common import Group

group = Group("filters", "ceramic foam filters")

group.calling(
    "create",
    "register a ceramic filter into stock",
    filters.create_filter,
    ("--code", _REQ),
    ("--material", {"required": True, "choices": specs.FILTER_MATERIALS}),
    ("--pore-ppi", _REQ_INT),
    ("--size-mm", _REQ_INT),
    ("--batch", _EMPTY),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--notes", _EMPTY),
    fields=("code", "material", "pore_ppi", "size_mm"),
    kwargs=("batch", "cost_cents", "notes"),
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
group.calling(
    "use-record",
    "record a filter's single pour",
    filters.record_use,
    ("--code", _REQ),
    ("--filter", _REQ),
    ("--heat", _REQ),
    ("--metal-kg", _REQ_INT),
    ("--verdict", {"required": True, "choices": specs.FILTER_VERDICTS}),
    ("--used-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "filter", "heat", "metal_kg", "verdict"),
    kwargs=("notes",),
    optional=("used_on",),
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
