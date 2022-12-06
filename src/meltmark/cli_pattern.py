"""Pattern-shop commands: tooling profiles, inspections and repairs."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import pattern_shop, specs
from meltmark.cli_common import Handler
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_cents


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    pattern = sub.add_parser("pattern", help="pattern shop: tooling lifecycle")
    psub = pattern.add_subparsers(dest="pattern_command", required=True)
    profile = psub.add_parser("profile-set", help="set storage location and tooling cost")
    profile.add_argument("code")
    profile.add_argument("--location", default="")
    profile.add_argument("--purchase-cost", default="0")
    profile.add_argument("--expected-castings", type=int)
    profile.add_argument("--acquired-on")
    profile.add_argument("--notes", default="")
    psub.add_parser("profile", help="show a tool with its profile").add_argument("code")
    locations = psub.add_parser("locations", help="list tooling by storage location")
    locations.add_argument("--location")
    inspect = psub.add_parser("inspect", help="record a tooling inspection")
    inspect.add_argument("--code", required=True)
    inspect.add_argument("--tooling", required=True)
    inspect.add_argument("--kind", required=True, choices=specs.TOOLING_INSPECTION_KINDS)
    inspect.add_argument("--result", required=True, choices=specs.TOOLING_INSPECTION_RESULTS)
    inspect.add_argument("--on", required=True, dest="inspected_on")
    inspect.add_argument("--next-due-on")
    inspect.add_argument("--inspector", default="")
    inspect.add_argument("--notes", default="")
    inspections = psub.add_parser("inspections", help="list tooling inspections")
    inspections.add_argument("--tooling")
    inspections.add_argument("--result", choices=specs.TOOLING_INSPECTION_RESULTS)
    due = psub.add_parser("due", help="tooling inspections due or never done")
    due.add_argument("--as-of")
    repair = psub.add_parser("repair-open", help="open a tooling repair")
    repair.add_argument("--code", required=True)
    repair.add_argument("--tooling", required=True)
    repair.add_argument("--description", required=True)
    repair.add_argument("--started-on", required=True)
    repair.add_argument("--cost", default="0")
    repair.add_argument("--vendor", default="")
    finish = psub.add_parser("repair-finish", help="complete a tooling repair")
    finish.add_argument("code")
    finish.add_argument("--completed-on", required=True)
    finish.add_argument("--final-cost")
    finish.add_argument("--hold", action="store_true", help="keep tool in maintenance")
    cancel = psub.add_parser("repair-cancel", help="cancel an open tooling repair")
    cancel.add_argument("code")
    cancel.add_argument("--reason", required=True)
    repairs = psub.add_parser("repairs", help="list tooling repairs")
    repairs.add_argument("--tooling")
    repairs.add_argument("--status", choices=specs.TOOLING_REPAIR_STATUSES)
    return {"pattern": _pattern}


def _pattern(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.pattern_command
    if command == "profile-set":
        return (
            pattern_shop.set_profile(
                store,
                config.actor,
                args.code,
                storage_location=args.location,
                purchase_cost_cents=parse_cents(args.purchase_cost),
                expected_castings=args.expected_castings,
                acquired_on=args.acquired_on,
                notes=args.notes,
            ),
            0,
        )
    if command == "profile":
        return pattern_shop.tool_profile(store, args.code), 0
    if command == "locations":
        return {"tooling": pattern_shop.list_by_location(store, args.location)}, 0
    if command == "inspect":
        return (
            pattern_shop.record_inspection(
                store,
                config.actor,
                args.code,
                args.tooling,
                args.kind,
                args.result,
                args.inspected_on,
                next_due_on=args.next_due_on,
                inspector=args.inspector,
                notes=args.notes,
            ),
            0,
        )
    if command == "inspections":
        rows = pattern_shop.list_inspections(store, args.tooling, args.result)
        return {"inspections": rows}, 0
    if command == "due":
        due_rows = pattern_shop.inspections_due(store, as_of=args.as_of)
        return {"due": due_rows}, 1 if due_rows else 0
    if command == "repair-open":
        return (
            pattern_shop.open_repair(
                store,
                config.actor,
                args.code,
                args.tooling,
                args.description,
                args.started_on,
                cost_cents=parse_cents(args.cost),
                vendor=args.vendor,
            ),
            0,
        )
    if command == "repair-finish":
        return (
            pattern_shop.finish_repair(
                store,
                config.actor,
                args.code,
                args.completed_on,
                final_cost_cents=parse_cents(args.final_cost) if args.final_cost else None,
                return_to_service=not args.hold,
            ),
            0,
        )
    if command == "repair-cancel":
        return pattern_shop.cancel_repair(store, config.actor, args.code, args.reason), 0
    repair_rows = pattern_shop.list_repairs(store, args.tooling, args.status)
    return {"repairs": repair_rows}, 0
