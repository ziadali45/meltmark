"""Plant-services commands: local exhaust ventilation hoods,
capture readings, filter changes and the capture-health report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import bulk_gas, degassing, lev, lubrication, shell_room, specs, surcharge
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

_LUBE_COMMANDS: tuple[Command, ...] = (
    (
        "point-create",
        "register a lubrication point with interval and dose",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--lubricant", _REQ),
        ("--kind", {"required": True, "choices": specs.LUBE_KINDS}),
        ("--interval-days", {"required": True, "type": int}),
        ("--asset", _EMPTY),
        ("--dose-ml", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "point-list",
        "list lubrication points",
        ("--asset", _EMPTY),
        ("--status", {"choices": specs.LUBE_POINT_STATUSES}),
    ),
    ("point-show", "show one point with its visit history", "code"),
    (
        "point-status",
        "move a point to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.LUBE_POINT_STATUSES}),
    ),
    (
        "complete",
        "record one lubrication visit; exit 1 on dry or contaminated",
        ("--code", _REQ),
        ("--point", _REQ),
        ("--quantity-ml", {"type": int, "default": 0}),
        ("--condition", {"choices": specs.LUBE_CONDITIONS, "default": "ok"}),
        ("--done-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "overdue points, abnormal findings, consumption", ("--as-of", _EMPTY)),
)


def _lube_complete(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    point = lubrication.complete_point(
        s,
        c.actor,
        a.code,
        a.point,
        quantity_ml=a.quantity_ml,
        condition=a.condition,
        done_on=a.done_on or None,
        notes=a.notes,
    )
    return point, 1 if a.condition in ("dry", "contaminated") else 0


def _lube_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = lubrication.lubrication_report(s, a.as_of or None)
    bad = report["overdue"] or report["abnormal_findings"]
    return report, 1 if bad else 0


_LUBE_ACTIONS: Actions = {
    "point-create": lambda s, c, a: ok(
        lubrication.create_point(
            s,
            c.actor,
            a.code,
            a.name,
            a.lubricant,
            a.kind,
            a.interval_days,
            asset_code=a.asset,
            dose_ml=a.dose_ml,
            notes=a.notes,
        )
    ),
    "point-list": lambda s, c, a: ok(
        {"points": lubrication.list_points(s, a.asset or None, a.status)}
    ),
    "point-show": lambda s, c, a: ok(lubrication.get_point(s, a.code)),
    "point-status": lambda s, c, a: ok(lubrication.set_point_status(s, c.actor, a.code, a.status)),
    "complete": _lube_complete,
    "report": _lube_report,
}

_GAS_COMMANDS: tuple[Command, ...] = (
    (
        "tank-create",
        "register a bulk gas tank",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--gas", {"required": True, "choices": specs.BULK_GASES}),
        ("--capacity-litres", {"required": True, "type": int}),
        ("--reorder-litres", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "tank-list",
        "list bulk gas tanks with levels",
        ("--gas", {"choices": specs.BULK_GASES}),
        ("--status", {"choices": specs.GAS_TANK_STATUSES}),
    ),
    ("tank-show", "show one tank with its event history", "code"),
    (
        "tank-status",
        "move a tank to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.GAS_TANK_STATUSES}),
    ),
    (
        "event-record",
        "record a delivery, consumption or adjustment; exit 1 below reorder",
        ("--code", _REQ),
        ("--tank", _REQ),
        ("--kind", {"required": True, "choices": specs.GAS_EVENT_KINDS}),
        ("--litres", {"required": True, "type": int}),
        ("--cost-cents", {"type": int, "default": 0}),
        ("--event-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "levels by gas and tanks below reorder point"),
)


def _gas_event(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    tank = bulk_gas.record_event(
        s,
        c.actor,
        a.code,
        a.tank,
        a.kind,
        a.litres,
        cost_cents=a.cost_cents,
        event_on=a.event_on or None,
        notes=a.notes,
    )
    return tank, 1 if tank["below_reorder"] else 0


def _gas_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = bulk_gas.gas_report(s)
    return report, 1 if report["below_reorder"] else 0


_GAS_ACTIONS: Actions = {
    "tank-create": lambda s, c, a: ok(
        bulk_gas.create_tank(
            s,
            c.actor,
            a.code,
            a.name,
            a.gas,
            a.capacity_litres,
            reorder_litres=a.reorder_litres,
            notes=a.notes,
        )
    ),
    "tank-list": lambda s, c, a: ok({"tanks": bulk_gas.list_tanks(s, a.gas, a.status)}),
    "tank-show": lambda s, c, a: ok(bulk_gas.get_tank(s, a.code)),
    "tank-status": lambda s, c, a: ok(bulk_gas.set_tank_status(s, c.actor, a.code, a.status)),
    "event-record": _gas_event,
    "report": _gas_report,
}

_DEGAS_COMMANDS: tuple[Command, ...] = (
    (
        "unit-create",
        "register a degassing unit with its hydrogen limit",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--kind", {"required": True, "choices": specs.DEGASSER_KINDS}),
        ("--hydrogen-limit-milli", {"required": True, "type": int}),
        ("--rotor-rpm", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "unit-list",
        "list degassing units",
        ("--kind", {"choices": specs.DEGASSER_KINDS}),
        ("--status", {"choices": specs.DEGASSER_STATUSES}),
    ),
    ("unit-show", "show one unit with its treatments", "code"),
    (
        "unit-status",
        "move a unit to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.DEGASSER_STATUSES}),
    ),
    (
        "treatment-record",
        "record a treatment; exit 1 when the melt is not ready",
        ("--code", _REQ),
        ("--degasser", _REQ),
        ("--minutes", {"required": True, "type": int}),
        ("--hydrogen-before-milli", {"required": True, "type": int}),
        ("--hydrogen-after-milli", {"required": True, "type": int}),
        ("--heat", _EMPTY),
        ("--alloy", _EMPTY),
        ("--treated-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "readiness by unit and alloy"),
)


def _degas_treatment(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    unit = degassing.record_treatment(
        s,
        c.actor,
        a.code,
        a.degasser,
        a.minutes,
        a.hydrogen_before_milli,
        a.hydrogen_after_milli,
        heat_code=a.heat,
        alloy_code=a.alloy,
        treated_on=a.treated_on or None,
        notes=a.notes,
    )
    return unit, 1 if unit["latest_verdict"] == "not_ready" else 0


def _degas_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = degassing.degassing_report(s)
    return report, 1 if report["not_ready"] else 0


_DEGAS_ACTIONS: Actions = {
    "unit-create": lambda s, c, a: ok(
        degassing.create_degasser(
            s,
            c.actor,
            a.code,
            a.name,
            a.kind,
            a.hydrogen_limit_milli,
            rotor_rpm=a.rotor_rpm,
            notes=a.notes,
        )
    ),
    "unit-list": lambda s, c, a: ok({"units": degassing.list_degassers(s, a.kind, a.status)}),
    "unit-show": lambda s, c, a: ok(degassing.get_degasser(s, a.code)),
    "unit-status": lambda s, c, a: ok(degassing.set_degasser_status(s, c.actor, a.code, a.status)),
    "treatment-record": _degas_treatment,
    "report": _degas_report,
}

_SHELL_COMMANDS: tuple[Command, ...] = (
    (
        "build-create",
        "start a shell build with its target layer count",
        ("--code", _REQ),
        ("--part", _REQ),
        ("--target-layers", {"required": True, "type": int}),
        ("--pattern", _EMPTY),
        ("--started-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "build-list",
        "list shell builds",
        ("--part", _EMPTY),
        ("--status", {"choices": specs.SHELL_BUILD_STATUSES}),
    ),
    ("build-show", "show one build with its layers", "code"),
    (
        "build-status",
        "move a build; ready needs the target layers",
        "code",
        ("--status", {"required": True, "choices": specs.SHELL_BUILD_STATUSES}),
    ),
    (
        "layer-add",
        "apply one coat in sequence",
        ("--code", _REQ),
        ("--build", _REQ),
        ("--kind", {"required": True, "choices": specs.SHELL_LAYER_KINDS}),
        ("--slurry", _EMPTY),
        ("--stucco", _EMPTY),
        ("--dried-minutes", {"type": int, "default": 0}),
        ("--applied-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "shell yield and builds short of target"),
)


def _shell_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = shell_room.shell_report(s)
    return report, 1 if report["scrapped"] else 0


_SHELL_ACTIONS: Actions = {
    "build-create": lambda s, c, a: ok(
        shell_room.create_build(
            s,
            c.actor,
            a.code,
            a.part,
            a.target_layers,
            pattern_code=a.pattern,
            started_on=a.started_on or None,
            notes=a.notes,
        )
    ),
    "build-list": lambda s, c, a: ok(
        {"builds": shell_room.list_builds(s, a.part or None, a.status)}
    ),
    "build-show": lambda s, c, a: ok(shell_room.get_build(s, a.code)),
    "build-status": lambda s, c, a: ok(shell_room.set_build_status(s, c.actor, a.code, a.status)),
    "layer-add": lambda s, c, a: ok(
        shell_room.add_layer(
            s,
            c.actor,
            a.code,
            a.build,
            a.kind,
            slurry=a.slurry,
            stucco=a.stucco,
            dried_minutes=a.dried_minutes,
            applied_on=a.applied_on or None,
            notes=a.notes,
        )
    ),
    "report": _shell_report,
}

_SURCHARGE_COMMANDS: tuple[Command, ...] = (
    (
        "index-create",
        "register a surcharge index with its base price",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--metal", {"required": True, "choices": specs.SURCHARGE_METALS}),
        ("--base-cents-per-kg", {"required": True, "type": int}),
        ("--notes", _EMPTY),
    ),
    (
        "index-list",
        "list surcharge indexes with movement",
        ("--metal", {"choices": specs.SURCHARGE_METALS}),
        ("--status", {"choices": specs.SURCHARGE_INDEX_STATUSES}),
    ),
    ("index-show", "show one index with its period points", "code"),
    (
        "index-status",
        "move an index to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.SURCHARGE_INDEX_STATUSES}),
    ),
    (
        "point-record",
        "record one period value, once per period",
        ("--code", _REQ),
        ("--index", _REQ),
        ("--period", _REQ),
        ("--value-cents-per-kg", {"required": True, "type": int}),
        ("--notes", _EMPTY),
    ),
    (
        "quote",
        "surcharge for one weight at the latest period",
        "code",
        ("--weight-kg", {"required": True, "type": int}),
        ("--pass-through-falls", {"action": "store_true"}),
    ),
    ("report", "movement by index; exit 1 when an index has no points"),
)


def _surcharge_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = surcharge.surcharge_report(s)
    return report, 1 if report["without_points"] else 0


_SURCHARGE_ACTIONS: Actions = {
    "index-create": lambda s, c, a: ok(
        surcharge.create_index(
            s, c.actor, a.code, a.name, a.metal, a.base_cents_per_kg, notes=a.notes
        )
    ),
    "index-list": lambda s, c, a: ok({"indexes": surcharge.list_indexes(s, a.metal, a.status)}),
    "index-show": lambda s, c, a: ok(surcharge.get_index(s, a.code)),
    "index-status": lambda s, c, a: ok(surcharge.set_index_status(s, c.actor, a.code, a.status)),
    "point-record": lambda s, c, a: ok(
        surcharge.record_point(
            s, c.actor, a.code, a.index, a.period, a.value_cents_per_kg, notes=a.notes
        )
    ),
    "quote": lambda s, c, a: ok(
        surcharge.quote_surcharge(s, a.code, a.weight_kg, a.pass_through_falls)
    ),
    "report": _surcharge_report,
}

_lev_register = group_register(
    "lev", "local exhaust ventilation", "lev_command", _COMMANDS, _ACTIONS
)
_lube_register = group_register(
    "lubrication", "lubrication points", "lubrication_command", _LUBE_COMMANDS, _LUBE_ACTIONS
)
_gas_register = group_register(
    "bulk-gas", "bulk gas tanks", "bulk_gas_command", _GAS_COMMANDS, _GAS_ACTIONS
)
_degas_register = group_register(
    "degassing", "melt degassing", "degassing_command", _DEGAS_COMMANDS, _DEGAS_ACTIONS
)
_shell_register = group_register(
    "shell-room", "ceramic shell builds", "shell_room_command", _SHELL_COMMANDS, _SHELL_ACTIONS
)
_surcharge_register = group_register(
    "surcharge",
    "metal surcharge indexes",
    "surcharge_command",
    _SURCHARGE_COMMANDS,
    _SURCHARGE_ACTIONS,
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register every plant-services group in this module."""
    handlers = _lev_register(sub)
    handlers.update(_lube_register(sub))
    handlers.update(_gas_register(sub))
    handlers.update(_degas_register(sub))
    handlers.update(_shell_register(sub))
    handlers.update(_surcharge_register(sub))
    return handlers
