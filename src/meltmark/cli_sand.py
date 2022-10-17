"""Molding sand commands: batches, lab tests, stock events, consumption.
Moisture and clay are percent, green strength kPa, mass kilograms."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import sand, specs
from meltmark.cli_common import Handler
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp, parse_cents, parse_deci_kpa, parse_grams


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    group = sub.add_parser("sand", help="molding sand batches, tests and stock")
    sand_sub = group.add_subparsers(dest="sand_command", required=True)
    add = sand_sub.add_parser("add", help="register a batch with its test ranges")
    add.add_argument("--code", required=True)
    add.add_argument("--name", required=True)
    add.add_argument("--kind", required=True, choices=specs.SAND_KINDS)
    add.add_argument("--moisture-min", required=True, help="percent")
    add.add_argument("--moisture-max", required=True, help="percent")
    add.add_argument("--permeability-min", required=True, type=int)
    add.add_argument("--permeability-max", required=True, type=int)
    add.add_argument("--green-strength-min", required=True, help="kPa")
    add.add_argument("--green-strength-max", required=True, help="kPa")
    add.add_argument("--clay-min", required=True, help="percent")
    add.add_argument("--clay-max", required=True, help="percent")
    add.add_argument("--cost-per-kg", default="0")
    sand_sub.add_parser("show", help="show one batch and its latest test").add_argument("code")
    listing = sand_sub.add_parser("list", help="list sand batches")
    listing.add_argument("--kind", choices=specs.SAND_KINDS)
    listing.add_argument("--status", choices=specs.SAND_BATCH_STATUSES)
    listing.add_argument("--search")
    status = sand_sub.add_parser("set-status", help="activate, quarantine or retire a batch")
    status.add_argument("code")
    status.add_argument("status", choices=specs.SAND_BATCH_STATUSES)
    test = sand_sub.add_parser("test-add", help="record a lab test for a batch")
    test.add_argument("--code", required=True)
    test.add_argument("--batch", required=True)
    test.add_argument("--moisture", required=True, help="percent")
    test.add_argument("--permeability", required=True, type=int)
    test.add_argument("--green-strength", required=True, help="kPa")
    test.add_argument("--clay", required=True, help="percent")
    test.add_argument("--tested-at")
    test.add_argument("--notes", default="")
    tests = sand_sub.add_parser("test-list", help="list sand lab tests")
    tests.add_argument("--batch")
    tests.add_argument("--verdict", choices=specs.SAND_VERDICTS)
    event = sand_sub.add_parser("event", help="prepare, reclaim, discard or adjust stock (kg)")
    event.add_argument("--code", required=True)
    event.add_argument("--batch", required=True)
    event.add_argument("--kind", required=True, choices=specs.SAND_EVENT_KINDS)
    event.add_argument("--mass-kg", required=True)
    event.add_argument("--notes", default="")
    consume = sand_sub.add_parser("consume", help="consume sand into a prepared mold (kg)")
    consume.add_argument("--mold", required=True)
    consume.add_argument("--batch", required=True)
    consume.add_argument("--mass-kg", required=True)
    sand_sub.add_parser("mold-cost", help="sand cost recorded for a mold").add_argument("mold")
    return {"sand": _sand}


def _sand(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.sand_command == "add":
        return (
            sand.create_batch(
                store,
                config.actor,
                args.code,
                args.name,
                args.kind,
                moisture_bp=(parse_bp(args.moisture_min), parse_bp(args.moisture_max)),
                permeability=(args.permeability_min, args.permeability_max),
                green_strength_dkpa=(
                    parse_deci_kpa(args.green_strength_min),
                    parse_deci_kpa(args.green_strength_max),
                ),
                clay_bp=(parse_bp(args.clay_min), parse_bp(args.clay_max)),
                cost_cents_per_kg=parse_cents(args.cost_per_kg),
            ),
            0,
        )
    if args.sand_command == "show":
        return sand.get_batch(store, args.code), 0
    if args.sand_command == "list":
        return {"sand_batches": sand.list_batches(store, args.kind, args.status, args.search)}, 0
    if args.sand_command == "set-status":
        return sand.set_batch_status(store, config.actor, args.code, args.status), 0
    if args.sand_command == "test-add":
        result = sand.record_test(
            store,
            config.actor,
            args.code,
            args.batch,
            parse_bp(args.moisture),
            args.permeability,
            parse_deci_kpa(args.green_strength),
            parse_bp(args.clay),
            tested_at=args.tested_at,
            notes=args.notes,
        )
        return result, 0 if result["verdict"] == "in_spec" else 1
    if args.sand_command == "test-list":
        return {"sand_tests": sand.list_tests(store, args.batch, args.verdict)}, 0
    if args.sand_command == "event":
        mass = parse_grams(args.mass_kg)
        return (
            sand.record_event(
                store, config.actor, args.code, args.batch, args.kind, mass, notes=args.notes
            ),
            0,
        )
    if args.sand_command == "consume":
        return (
            sand.consume_for_mold(
                store, config.actor, args.mold, args.batch, parse_grams(args.mass_kg)
            ),
            0,
        )
    return sand.mold_sand_cost(store, args.mold), 0
