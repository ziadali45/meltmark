"""Plant-services commands: local exhaust ventilation hoods,
capture readings, filter changes and the capture-health report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import lev, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_COMMANDS: tuple[Command, ...] = (
    (
        "hood-create",
        "register an extraction hood with its design velocity",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--kind", {"required": True, "choices": specs.LEV_HOOD_KINDS}),
        ("--design-velocity-milli-ms", {"required": True, "type": int}),
        ("--area", _EMPTY),
        ("--duct-diameter-mm", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "hood-list",
        "list extraction hoods",
        ("--area", _EMPTY),
        ("--status", {"choices": specs.LEV_HOOD_STATUSES}),
    ),
    ("hood-show", "show one hood with readings and filter changes", "code"),
    (
        "hood-status",
        "move a hood to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.LEV_HOOD_STATUSES}),
    ),
    (
        "reading-record",
        "measure capture velocity against design; exit 1 on fail",
        ("--code", _REQ),
        ("--hood", _REQ),
        ("--face-velocity-milli-ms", {"required": True, "type": int}),
        ("--duct-pressure-pa", {"type": int, "default": 0}),
        ("--read-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "filter-record",
        "record a filter change with its cost",
        ("--code", _REQ),
        ("--hood", _REQ),
        ("--kind", {"required": True, "choices": specs.LEV_FILTER_KINDS}),
        ("--pressure-drop-pa", {"type": int, "default": 0}),
        ("--cost-cents", {"type": int, "default": 0}),
        ("--changed-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "capture health: failing hoods and stale readings", ("--as-of", _EMPTY)),
)


def _reading_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    hood = lev.record_reading(
        s,
        c.actor,
        a.code,
        a.hood,
        a.face_velocity_milli_ms,
        duct_pressure_pa=a.duct_pressure_pa,
        read_on=a.read_on or None,
        notes=a.notes,
    )
    return hood, 1 if hood["latest_verdict"] == "fail" else 0


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = lev.lev_report(s, a.as_of or None)
    bad = report["failing_capture"] or report["overdue_readings"]
    return report, 1 if bad else 0


_ACTIONS: Actions = {
    "hood-create": lambda s, c, a: ok(
        lev.create_hood(
            s,
            c.actor,
            a.code,
            a.name,
            a.kind,
            a.design_velocity_milli_ms,
            area=a.area,
            duct_diameter_mm=a.duct_diameter_mm,
            notes=a.notes,
        )
    ),
    "hood-list": lambda s, c, a: ok({"hoods": lev.list_hoods(s, a.area or None, a.status)}),
    "hood-show": lambda s, c, a: ok(lev.get_hood(s, a.code)),
    "hood-status": lambda s, c, a: ok(lev.set_hood_status(s, c.actor, a.code, a.status)),
    "reading-record": _reading_record,
    "filter-record": lambda s, c, a: ok(
        lev.record_filter_change(
            s,
            c.actor,
            a.code,
            a.hood,
            a.kind,
            pressure_drop_pa=a.pressure_drop_pa,
            cost_cents=a.cost_cents,
            changed_on=a.changed_on or None,
            notes=a.notes,
        )
    ),
    "report": _report,
}

register = group_register("lev", "local exhaust ventilation", "lev_command", _COMMANDS, _ACTIONS)
