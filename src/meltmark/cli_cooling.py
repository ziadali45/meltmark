"""Cooling water commands: systems, chemistry tests, treatments
and the overdue-test report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cooling, specs
from meltmark.cli_common import COST_CENTS_ARG as _COST_CENTS
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_COOLING_COMMANDS: tuple[Command, ...] = (
    (
        "system-create",
        "register a cooling water system",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--kind", {"required": True, "choices": specs.COOLING_SYSTEM_KINDS}),
        ("--volume-litres", {"required": True, "type": int}),
        ("--serves", _EMPTY),
        ("--flow-litres-min", {"type": int, "default": 0}),
        ("--ph-min-milli", {"type": int, "default": 7000}),
        ("--ph-max-milli", {"type": int, "default": 9000}),
        ("--conductivity-max-us", {"type": int, "default": 2500}),
        ("--hardness-max-mg-l", {"type": int, "default": 300}),
        ("--cycles-max-milli", {"type": int, "default": 4000}),
        ("--test-interval-days", {"type": int, "default": 7}),
        ("--notes", _EMPTY),
    ),
    (
        "system-list",
        "list cooling systems",
        ("--kind", {"choices": specs.COOLING_SYSTEM_KINDS}),
        ("--status", {"choices": specs.COOLING_SYSTEM_STATUSES}),
    ),
    ("system-show", "show a system with tests and treatments", "code"),
    (
        "system-status",
        "move a system to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.COOLING_SYSTEM_STATUSES}),
    ),
    (
        "test-record",
        "record a chemistry test; cycles and verdict derived",
        ("--code", _REQ),
        ("--system", _REQ),
        ("--ph-milli", {"required": True, "type": int}),
        ("--conductivity-us", {"required": True, "type": int}),
        ("--makeup-conductivity-us", {"required": True, "type": int}),
        ("--hardness-mg-l", {"required": True, "type": int}),
        ("--tested-on", _EMPTY),
        ("--chlorine-milli-mg-l", {"type": int, "default": 0}),
    ),
    (
        "treatment-record",
        "record a treatment dose or blowdown",
        ("--code", _REQ),
        ("--system", _REQ),
        ("--kind", {"required": True, "choices": specs.WATER_TREATMENT_KINDS}),
        ("--treated-on", _EMPTY),
        ("--quantity-milli", {"type": int, "default": 0}),
        ("--unit", _EMPTY),
        _COST_CENTS,
        ("--notes", _EMPTY),
    ),
    ("report", "cooling report: overdue tests and treatment spend", ("--as-of", _EMPTY)),
)


def _system_create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        cooling.create_system(
            s,
            c.actor,
            a.code,
            a.name,
            a.kind,
            a.volume_litres,
            serves=a.serves,
            flow_litres_min=a.flow_litres_min,
            ph_min_milli=a.ph_min_milli,
            ph_max_milli=a.ph_max_milli,
            conductivity_max_us=a.conductivity_max_us,
            hardness_max_mg_l=a.hardness_max_mg_l,
            cycles_max_milli=a.cycles_max_milli,
            test_interval_days=a.test_interval_days,
            notes=a.notes,
        )
    )


def _test_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = cooling.record_test(
        s,
        c.actor,
        a.code,
        a.system,
        a.ph_milli,
        a.conductivity_us,
        a.makeup_conductivity_us,
        a.hardness_mg_l,
        tested_on=a.tested_on or None,
        chlorine_milli_mg_l=a.chlorine_milli_mg_l,
    )
    return result, 1 if result["recorded_test"]["verdict"] == "action_required" else 0


def _treatment_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        cooling.record_treatment(
            s,
            c.actor,
            a.code,
            a.system,
            a.kind,
            treated_on=a.treated_on or None,
            quantity_milli=a.quantity_milli,
            unit=a.unit,
            cost_cents=a.cost_cents,
            notes=a.notes,
        )
    )


_COOLING_ACTIONS: Actions = {
    "system-create": _system_create,
    "system-list": lambda s, c, a: ok({"systems": cooling.list_systems(s, a.kind, a.status)}),
    "system-show": lambda s, c, a: ok(cooling.get_system(s, a.code)),
    "system-status": lambda s, c, a: ok(cooling.set_status(s, c.actor, a.code, a.status)),
    "test-record": _test_record,
    "treatment-record": _treatment_record,
    "report": lambda s, c, a: ok(cooling.cooling_report(s, a.as_of or None)),
}

register = group_register(
    "cooling", "cooling water systems", "cooling_command", _COOLING_COMMANDS, _COOLING_ACTIONS
)
