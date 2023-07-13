"""Heat treatment commands: units, cycles and certificates."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cli_common, specs, treatment, treatment_cycles
from meltmark.cli_common import Action, Handler, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_grams

_R = cli_common.REQUIRED
_AT = {"help": "ISO timestamp with offset"}
_AT_R = {"required": True, "help": "ISO timestamp with offset"}
_INT_R = {"required": True, "type": int}


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    unit = group_subparsers(sub, "treatment-unit", "heat treatment units", "unit_command")
    add_command(
        unit, "add", "register a furnace, oven or quench tank",
        ("--code", _R), ("--name", _R),
        ("--kind", {"required": True, "choices": specs.TREATMENT_UNIT_KINDS}),
        ("--capacity-kg", _R),
    )  # fmt: skip
    add_command(unit, "list", "list treatment units with cycle counts")
    add_command(
        unit, "set-status", "set a unit available/maintenance/retired", "code",
        ("status", {"choices": specs.TREATMENT_UNIT_STATUSES}),
    )  # fmt: skip
    cycle = group_subparsers(sub, "treatment", "heat treatment cycles", "cycle_command")
    add_command(
        cycle, "schedule", "book a cycle on a unit for a lot",
        ("--code", _R), ("--unit", _R), ("--lot", _R),
        ("--kind", {"required": True, "choices": specs.TREATMENT_KINDS}),
        ("--start", _AT_R), ("--end", _AT_R),
        ("--peak-temp-c", _INT_R), ("--soak-minutes", _INT_R),
        ("--load-kg", _R),
    )  # fmt: skip
    add_command(cycle, "show", "show one cycle", "code")
    add_command(
        cycle, "list", "list cycles",
        ("--status", {"choices": specs.CYCLE_STATUSES}), "--unit",
    )  # fmt: skip
    add_command(cycle, "start", "start a planned cycle", "code", ("--at", _AT))
    add_command(
        cycle, "complete", "complete a running cycle", "code",
        ("--hardness-hb", {"type": int}), ("--at", _AT),
    )  # fmt: skip
    add_command(cycle, "cancel", "cancel a planned cycle", "code")
    add_command(
        cycle, "certificate", "certificate data for a completed cycle", "code"
    )  # fmt: skip
    return {"treatment-unit": _unit, "treatment": _cycle}


def _unit(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _UNIT[args.unit_command](store, config, args)


def _cycle(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _CYCLE[args.cycle_command](store, config, args)


_UNIT: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        treatment.create_unit(s, c.actor, a.code, a.name, a.kind, parse_grams(a.capacity_kg))
    ),
    "list": lambda s, c, a: ok({"treatment_units": treatment.list_units(s)}),
    "set-status": lambda s, c, a: ok(treatment.set_unit_status(s, c.actor, a.code, a.status)),
}

_CYCLE: dict[str, Action] = {
    "schedule": lambda s, c, a: ok(
        treatment.schedule_cycle(
            s,
            c.actor,
            a.code,
            a.unit,
            a.lot,
            a.kind,
            a.start,
            a.end,
            a.peak_temp_c,
            a.soak_minutes,
            parse_grams(a.load_kg),
        )
    ),
    "show": lambda s, c, a: ok(treatment.get_cycle(s, a.code)),
    "list": lambda s, c, a: ok({"cycles": treatment.list_cycles(s, a.status, a.unit)}),
    "start": lambda s, c, a: ok(treatment_cycles.start_cycle(s, c.actor, a.code, at=a.at)),
    "complete": lambda s, c, a: ok(
        treatment_cycles.complete_cycle(s, c.actor, a.code, hardness_hb=a.hardness_hb, at=a.at)
    ),
    "cancel": lambda s, c, a: ok(treatment_cycles.cancel_cycle(s, c.actor, a.code)),
    "certificate": lambda s, c, a: ok(treatment_cycles.certificate(s, a.code)),
}
