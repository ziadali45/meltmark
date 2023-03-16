"""Pattern-shop commands: tooling profiles, inspections and repairs."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import pattern_dimensions, pattern_shop, specs, tooling_forecast, tooling_life
from meltmark.cli_common import Handler, group_subparsers, ok
from meltmark.config import Config
from meltmark.errors import ValidationError
from meltmark.store import Store
from meltmark.units import parse_cents, parse_micrometres


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    psub = group_subparsers(sub, "pattern", "pattern shop: tooling lifecycle", "pattern_command")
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
    dimension = psub.add_parser("dimension-define", help="declare a checked dimension (mm)")
    dimension.add_argument("code")
    dimension.add_argument("--name", required=True)
    dimension.add_argument("--nominal-mm", required=True)
    dimension.add_argument("--tolerance-mm", required=True)
    measure = psub.add_parser("dimension-measure", help="measure a declared dimension (mm)")
    measure.add_argument("--code", required=True)
    measure.add_argument("--tooling", required=True)
    measure.add_argument("--name", required=True)
    measure.add_argument("--measured-mm", required=True)
    measure.add_argument("--on", required=True, dest="measured_on")
    psub.add_parser("dimensions", help="list dimensions with latest readings").add_argument("code")
    usage = psub.add_parser("usage-record", help="record castings made with a tool")
    usage.add_argument("--code", required=True)
    usage.add_argument("--tooling", required=True)
    usage.add_argument("--castings", required=True, type=int)
    usage.add_argument("--on", required=True, dest="used_on")
    usage.add_argument("--mold")
    usage.add_argument("--notes", default="")
    psub.add_parser("usage", help="castings credited to a tool").add_argument("code")
    psub.add_parser("amortisation", help="tooling cost per casting").add_argument("code")
    retire = psub.add_parser("retire", help="retire a tool with a reason")
    retire.add_argument("code")
    retire.add_argument("--reason", required=True, choices=specs.TOOLING_RETIREMENT_REASONS)
    retire.add_argument("--notes", default="")
    forecast = psub.add_parser("forecast", help="project tooling life exhaustion")
    forecast.add_argument("code")
    forecast.add_argument("--as-of", required=True)
    fleet = psub.add_parser("fleet-forecast", help="all tools by projected exhaustion")
    fleet.add_argument("--as-of", required=True)
    fleet.add_argument("--within-days", type=int, default=180)
    overdue = psub.add_parser("overdue-inspections", help="tools owing an inspection")
    overdue.add_argument("--as-of", required=True)
    psub.add_parser("repair-burden", help="repair spend against purchase price")
    return {"pattern": _pattern}


def _pattern_dimensions_usage(
    store: Store, config: Config, args: argparse.Namespace
) -> tuple[Any, int] | None:
    """Dimension, usage, amortisation and retirement commands; None when
    the command belongs to the profile/inspection/repair group."""
    command = args.pattern_command
    if command == "dimension-define":
        return ok(
            pattern_dimensions.define_dimension(
                store,
                config.actor,
                args.code,
                args.name,
                parse_micrometres(args.nominal_mm),
                parse_micrometres(args.tolerance_mm),
            )
        )
    if command == "dimension-measure":
        measured = pattern_dimensions.record_dimension_reading(
            store,
            config.actor,
            args.code,
            args.tooling,
            args.name,
            parse_micrometres(args.measured_mm),
            args.measured_on,
        )
        return measured, 0 if measured["verdict"] == "pass" else 1
    if command == "dimensions":
        return ok({"dimensions": pattern_dimensions.list_dimensions(store, args.code)})
    if command == "usage-record":
        return ok(
            tooling_life.record_usage(
                store,
                config.actor,
                args.code,
                args.tooling,
                args.castings,
                args.used_on,
                mold_code=args.mold,
                notes=args.notes,
            )
        )
    if command == "usage":
        return ok(tooling_life.usage_summary(store, args.code))
    if command == "amortisation":
        return ok(tooling_life.amortisation(store, args.code))
    if command == "retire":
        return ok(
            tooling_life.retire_tooling(
                store, config.actor, args.code, args.reason, notes=args.notes
            )
        )
    if command == "forecast":
        return ok(tooling_forecast.forecast(store, args.code, args.as_of))
    if command == "fleet-forecast":
        fleet = tooling_forecast.fleet_forecast(store, args.as_of, args.within_days)
        return fleet, 1 if fleet["decision_due_count"] else 0
    if command == "overdue-inspections":
        overdue = tooling_forecast.overdue_inspections(store, args.as_of)
        return overdue, 1 if overdue["overdue_count"] else 0
    if command == "repair-burden":
        burden = tooling_forecast.repair_burden(store)
        return burden, 1 if burden["exceeding_count"] else 0
    return None


def _pattern(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.pattern_command
    if command == "profile-set":
        return ok(
            pattern_shop.set_profile(
                store,
                config.actor,
                args.code,
                storage_location=args.location,
                purchase_cost_cents=parse_cents(args.purchase_cost),
                expected_castings=args.expected_castings,
                acquired_on=args.acquired_on,
                notes=args.notes,
            )
        )
    if command == "profile":
        return ok(pattern_shop.tool_profile(store, args.code))
    if command == "locations":
        return ok({"tooling": pattern_shop.list_by_location(store, args.location)})
    if command == "inspect":
        return ok(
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
            )
        )
    if command == "inspections":
        return ok({"inspections": pattern_shop.list_inspections(store, args.tooling, args.result)})
    if command == "due":
        due_rows = pattern_shop.inspections_due(store, as_of=args.as_of)
        return {"due": due_rows}, 1 if due_rows else 0
    if command == "repair-open":
        return ok(
            pattern_shop.open_repair(
                store,
                config.actor,
                args.code,
                args.tooling,
                args.description,
                args.started_on,
                cost_cents=parse_cents(args.cost),
                vendor=args.vendor,
            )
        )
    if command == "repair-finish":
        return ok(
            pattern_shop.finish_repair(
                store,
                config.actor,
                args.code,
                args.completed_on,
                final_cost_cents=parse_cents(args.final_cost) if args.final_cost else None,
                return_to_service=not args.hold,
            )
        )
    if command == "repair-cancel":
        return ok(pattern_shop.cancel_repair(store, config.actor, args.code, args.reason))
    if command == "repairs":
        return ok({"repairs": pattern_shop.list_repairs(store, args.tooling, args.status)})
    handled = _pattern_dimensions_usage(store, config, args)
    if handled is None:
        raise ValidationError(f"unknown pattern command: {command!r}")
    return handled
