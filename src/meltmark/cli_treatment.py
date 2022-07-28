"""Heat treatment commands: units, cycles and certificates."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, treatment, treatment_cycles
from meltmark.cli_common import Handler
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_grams


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    unit = sub.add_parser("treatment-unit", help="heat treatment units")
    unit_sub = unit.add_subparsers(dest="unit_command", required=True)
    uadd = unit_sub.add_parser("add", help="register a furnace, oven or quench tank")
    uadd.add_argument("--code", required=True)
    uadd.add_argument("--name", required=True)
    uadd.add_argument("--kind", required=True, choices=specs.TREATMENT_UNIT_KINDS)
    uadd.add_argument("--capacity-kg", required=True)
    unit_sub.add_parser("list", help="list treatment units with cycle counts")
    ustatus = unit_sub.add_parser("set-status", help="set a unit available/maintenance/retired")
    ustatus.add_argument("code")
    ustatus.add_argument("status", choices=specs.TREATMENT_UNIT_STATUSES)

    cycle = sub.add_parser("treatment", help="heat treatment cycles")
    cycle_sub = cycle.add_subparsers(dest="cycle_command", required=True)
    schedule = cycle_sub.add_parser("schedule", help="book a cycle on a unit for a lot")
    schedule.add_argument("--code", required=True)
    schedule.add_argument("--unit", required=True)
    schedule.add_argument("--lot", required=True)
    schedule.add_argument("--kind", required=True, choices=specs.TREATMENT_KINDS)
    schedule.add_argument("--start", required=True, help="ISO timestamp with offset")
    schedule.add_argument("--end", required=True, help="ISO timestamp with offset")
    schedule.add_argument("--peak-temp-c", required=True, type=int)
    schedule.add_argument("--soak-minutes", required=True, type=int)
    schedule.add_argument("--load-kg", required=True)
    cycle_sub.add_parser("show", help="show one cycle").add_argument("code")
    listing = cycle_sub.add_parser("list", help="list cycles")
    listing.add_argument("--status", choices=specs.CYCLE_STATUSES)
    listing.add_argument("--unit")
    start = cycle_sub.add_parser("start", help="start a planned cycle")
    start.add_argument("code")
    start.add_argument("--at", help="ISO timestamp with offset")
    complete = cycle_sub.add_parser("complete", help="complete a running cycle")
    complete.add_argument("code")
    complete.add_argument("--hardness-hb", type=int)
    complete.add_argument("--at", help="ISO timestamp with offset")
    cycle_sub.add_parser("cancel", help="cancel a planned cycle").add_argument("code")
    cycle_sub.add_parser("certificate", help="certificate data for a completed cycle").add_argument(
        "code"
    )
    return {"treatment-unit": _unit, "treatment": _cycle}


def _unit(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.unit_command == "add":
        return (
            treatment.create_unit(
                store,
                config.actor,
                args.code,
                args.name,
                args.kind,
                parse_grams(args.capacity_kg),
            ),
            0,
        )
    if args.unit_command == "list":
        return {"treatment_units": treatment.list_units(store)}, 0
    return treatment.set_unit_status(store, config.actor, args.code, args.status), 0


def _cycle(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.cycle_command == "schedule":
        return (
            treatment.schedule_cycle(
                store,
                config.actor,
                args.code,
                args.unit,
                args.lot,
                args.kind,
                args.start,
                args.end,
                args.peak_temp_c,
                args.soak_minutes,
                parse_grams(args.load_kg),
            ),
            0,
        )
    if args.cycle_command == "show":
        return treatment.get_cycle(store, args.code), 0
    if args.cycle_command == "list":
        return {"cycles": treatment.list_cycles(store, args.status, args.unit)}, 0
    if args.cycle_command == "start":
        return treatment_cycles.start_cycle(store, config.actor, args.code, at=args.at), 0
    if args.cycle_command == "complete":
        return (
            treatment_cycles.complete_cycle(
                store, config.actor, args.code, hardness_hb=args.hardness_hb, at=args.at
            ),
            0,
        )
    if args.cycle_command == "cancel":
        return treatment_cycles.cancel_cycle(store, config.actor, args.code), 0
    return treatment_cycles.certificate(store, args.code), 0
