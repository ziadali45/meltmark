"""Paint-booth commands: booths, airflow readings, filter
changes and the failing-booth report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import booths, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Group, ok

group = Group("booths", "paint booths")

group.add(
    "booth-create",
    "register a paint booth with its design airflow",
    ("--code", _REQ),
    ("--name", _REQ),
    ("--design-velocity-milli", {"type": int, "default": 500}),
    ("--max-pressure-pa", {"type": int, "default": 250}),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        booths.create_booth(
            s,
            c.actor,
            a.code,
            a.name,
            design_velocity_milli=a.design_velocity_milli,
            max_pressure_pa=a.max_pressure_pa,
            notes=a.notes,
        )
    ),
)
group.listing(
    "booth-list",
    "list booths with latest verdict",
    "booths",
    booths.list_booths,
    ("--status", {"choices": specs.BOOTH_STATUSES}),
    filters=("status",),
)
group.showing("booth-show", "show one booth with readings and filter changes", booths.get_booth)
group.status(
    "booth-status", "move a booth to a new status", booths.set_booth_status, specs.BOOTH_STATUSES
)
group.add(
    "reading-record",
    "record a face-velocity and pressure reading",
    ("--code", _REQ),
    ("--booth", _REQ),
    ("--velocity-milli", {"required": True, "type": int}),
    ("--pressure-pa", {"required": True, "type": int}),
    ("--read-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        booths.record_reading(
            s,
            c.actor,
            a.code,
            a.booth,
            a.velocity_milli,
            a.pressure_pa,
            read_on=a.read_on or None,
            notes=a.notes,
        )
    ),
)
group.add(
    "filter-change",
    "record a filter change with its cost",
    ("--code", _REQ),
    ("--booth", _REQ),
    ("--filter-kind", _EMPTY),
    ("--cost-cents", {"type": int, "default": 0}),
    ("--changed-on", _EMPTY),
    ("--notes", _EMPTY),
    action=lambda s, c, a: ok(
        booths.change_filter(
            s,
            c.actor,
            a.code,
            a.booth,
            filter_kind=a.filter_kind,
            cost_cents=a.cost_cents,
            changed_on=a.changed_on or None,
            notes=a.notes,
        )
    ),
)
group.reporting(
    "report",
    "failing and watch booths, unmeasured booths, filter cost",
    booths.report,
    "failing",
    "never_measured",
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the paint-booth command group."""
    return group.register(sub)
