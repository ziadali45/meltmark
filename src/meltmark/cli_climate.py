"""Pattern-store climate commands: zones, readings and the
excursion and overdue report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import climate
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import (
    Actions,
    Command,
    Config,
    Store,
    group_register,
    list_action,
    ok,
    show_action,
)

_COMMANDS: tuple[Command, ...] = (
    (
        "zone-create",
        "register a climate-controlled storage zone",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--humidity-min-bp", {"type": int, "default": 4000}),
        ("--humidity-max-bp", {"type": int, "default": 6000}),
        ("--temp-min-c", {"type": int, "default": 10}),
        ("--temp-max-c", {"type": int, "default": 25}),
        ("--reading-interval-days", {"type": int, "default": 7}),
        ("--notes", _EMPTY),
    ),
    ("zone-list", "list zones with latest verdict"),
    ("zone-show", "show one zone with its readings", "code"),
    (
        "reading-record",
        "record a humidity and temperature reading",
        ("--code", _REQ),
        ("--zone", _REQ),
        ("--humidity-bp", {"required": True, "type": int}),
        ("--temp-c", {"required": True, "type": int}),
        ("--read-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "excursions, watch zones and overdue readings", ("--as-of", _EMPTY)),
)


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = climate.report(s, as_of=a.as_of or None)
    bad = report["excursions"] or report["overdue"] or report["never_read"]
    return report, 1 if bad else 0


_ACTIONS: Actions = {
    "zone-create": lambda s, c, a: ok(
        climate.create_zone(
            s,
            c.actor,
            a.code,
            a.name,
            humidity_min_bp=a.humidity_min_bp,
            humidity_max_bp=a.humidity_max_bp,
            temp_min_c=a.temp_min_c,
            temp_max_c=a.temp_max_c,
            reading_interval_days=a.reading_interval_days,
            notes=a.notes,
        )
    ),
    "zone-list": list_action("zones", climate.list_zones),
    "zone-show": show_action(climate.get_zone),
    "reading-record": lambda s, c, a: ok(
        climate.record_reading(
            s,
            c.actor,
            a.code,
            a.zone,
            a.humidity_bp,
            a.temp_c,
            read_on=a.read_on or None,
            notes=a.notes,
        )
    ),
    "report": _report,
}


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the climate command group."""
    return group_register(
        "climate", "pattern-store climate", "climate_command", _COMMANDS, _ACTIONS
    )(sub)
