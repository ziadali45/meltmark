"""Paint-booth commands: booths, airflow readings, filter
changes and the failing-booth report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import booths, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_COMMANDS: tuple[Command, ...] = (
    (
        "booth-create",
        "register a paint booth with its design airflow",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--design-velocity-milli", {"type": int, "default": 500}),
        ("--max-pressure-pa", {"type": int, "default": 250}),
        ("--notes", _EMPTY),
    ),
    (
        "booth-list",
        "list booths with latest verdict",
        ("--status", {"choices": specs.BOOTH_STATUSES}),
    ),
    ("booth-show", "show one booth with readings and filter changes", "code"),
    (
        "booth-status",
        "move a booth to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.BOOTH_STATUSES}),
    ),
    (
        "reading-record",
        "record a face-velocity and pressure reading",
        ("--code", _REQ),
        ("--booth", _REQ),
        ("--velocity-milli", {"required": True, "type": int}),
        ("--pressure-pa", {"required": True, "type": int}),
        ("--read-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "filter-change",
        "record a filter change with its cost",
        ("--code", _REQ),
        ("--booth", _REQ),
        ("--filter-kind", _EMPTY),
        ("--cost-cents", {"type": int, "default": 0}),
        ("--changed-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "failing and watch booths, unmeasured booths, filter cost"),
)


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = booths.report(s)
    bad = report["failing"] or report["never_measured"]
    return report, 1 if bad else 0


_ACTIONS: Actions = {
    "booth-create": lambda s, c, a: ok(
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
    "booth-list": lambda s, c, a: ok({"booths": booths.list_booths(s, a.status)}),
    "booth-show": lambda s, c, a: ok(booths.get_booth(s, a.code)),
    "booth-status": lambda s, c, a: ok(booths.set_booth_status(s, c.actor, a.code, a.status)),
    "reading-record": lambda s, c, a: ok(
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
    "filter-change": lambda s, c, a: ok(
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
    "report": _report,
}


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the paint-booth command group."""
    return group_register("booths", "paint booths", "booths_command", _COMMANDS, _ACTIONS)(sub)
