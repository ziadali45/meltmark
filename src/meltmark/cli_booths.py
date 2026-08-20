"""Paint-booth commands: booths, airflow readings, filter
changes and the failing-booth report."""

from __future__ import annotations

from meltmark import booths, specs
from meltmark.cli_common import COST_CENTS_ARG as _COST_CENTS
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Group

group = Group("booths", "paint booths")

group.calling(
    "booth-create",
    "register a paint booth with its design airflow",
    booths.create_booth,
    ("--code", _REQ),
    ("--name", _REQ),
    ("--design-velocity-milli", {"type": int, "default": 500}),
    ("--max-pressure-pa", {"type": int, "default": 250}),
    ("--notes", _EMPTY),
    fields=("code", "name"),
    kwargs=("design_velocity_milli", "max_pressure_pa", "notes"),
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
group.calling(
    "reading-record",
    "record a face-velocity and pressure reading",
    booths.record_reading,
    ("--code", _REQ),
    ("--booth", _REQ),
    ("--velocity-milli", {"required": True, "type": int}),
    ("--pressure-pa", {"required": True, "type": int}),
    ("--read-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "booth", "velocity_milli", "pressure_pa"),
    kwargs=("notes",),
    optional=("read_on",),
)
group.calling(
    "filter-change",
    "record a filter change with its cost",
    booths.change_filter,
    ("--code", _REQ),
    ("--booth", _REQ),
    ("--filter-kind", _EMPTY),
    _COST_CENTS,
    ("--changed-on", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "booth"),
    kwargs=("filter_kind", "cost_cents", "notes"),
    optional=("changed_on",),
)
group.reporting(
    "report",
    "failing and watch booths, unmeasured booths, filter cost",
    booths.report,
    "failing",
    "never_measured",
)
