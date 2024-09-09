"""Pattern-shop commands: tooling profiles, inspections and repairs."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import (
    pattern_dimensions,
    pattern_shop,
    pattern_yield,
    specs,
    tooling_costs,
    tooling_forecast,
    tooling_life,
    tooling_locations,
)
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Handlers, add_command, group_subparsers, ok
from meltmark.cli_common import SubParsers as _PatternSubs
from meltmark.config import Config
from meltmark.errors import ValidationError
from meltmark.store import Store
from meltmark.units import parse_cents, parse_micrometres


def register(
    sub: _PatternSubs,
) -> Handlers:
    """Register pattern shop tooling commands."""
    psub = group_subparsers(sub, "pattern", "pattern shop: tooling lifecycle", "pattern_command")
    add_command(psub, "profile-set", "set storage location and tooling cost", "code",
                ("--location", _EMPTY), ("--purchase-cost", {"default": "0"}),
                ("--expected-castings", {"type": int}), "--acquired-on",
                ("--notes", _EMPTY))  # fmt: skip
    add_command(psub, "profile", "show a tool with its profile", "code")
    add_command(psub, "locations", "list tooling by storage location", "--location")
    add_command(psub, "inspect", "record a tooling inspection", ("--code", _REQ),
                ("--tooling", _REQ),
                ("--kind", {"required": True, "choices": specs.TOOLING_INSPECTION_KINDS}),
                ("--result", {"required": True, "choices": specs.TOOLING_INSPECTION_RESULTS}),
                ("--on", {"required": True, "dest": "inspected_on"}), "--next-due-on",
                ("--inspector", _EMPTY), ("--notes", _EMPTY))  # fmt: skip
    add_command(psub, "inspections", "list tooling inspections", "--tooling",
                ("--result", {"choices": specs.TOOLING_INSPECTION_RESULTS}))  # fmt: skip
    add_command(psub, "due", "tooling inspections due or never done", "--as-of")
    add_command(psub, "repair-open", "open a tooling repair", ("--code", _REQ),
                ("--tooling", _REQ), ("--description", _REQ), ("--started-on", _REQ),
                ("--cost", {"default": "0"}), ("--vendor", _EMPTY))  # fmt: skip
    add_command(psub, "repair-finish", "complete a tooling repair", "code",
                ("--completed-on", _REQ), "--final-cost",
                ("--hold", {"action": "store_true",
                            "help": "keep tool in maintenance"}))  # fmt: skip
    add_command(psub, "repair-cancel", "cancel an open tooling repair", "code",
                ("--reason", _REQ))  # fmt: skip
    add_command(psub, "repairs", "list tooling repairs", "--tooling",
                ("--status", {"choices": specs.TOOLING_REPAIR_STATUSES}))  # fmt: skip
    add_command(psub, "dimension-define", "declare a checked dimension (mm)", "code",
                ("--name", _REQ), ("--nominal-mm", _REQ),
                ("--tolerance-mm", _REQ))  # fmt: skip
    add_command(psub, "dimension-measure", "measure a declared dimension (mm)",
                ("--code", _REQ), ("--tooling", _REQ), ("--name", _REQ),
                ("--measured-mm", _REQ),
                ("--on", {"required": True, "dest": "measured_on"}))  # fmt: skip
    add_command(psub, "dimensions", "list dimensions with latest readings", "code")
    add_command(psub, "usage-record", "record castings made with a tool", ("--code", _REQ),
                ("--tooling", _REQ), ("--castings", {"required": True, "type": int}),
                ("--on", {"required": True, "dest": "used_on"}), "--mold",
                ("--notes", _EMPTY))  # fmt: skip
    add_command(psub, "usage", "castings credited to a tool", "code")
    add_command(psub, "amortisation", "tooling cost per casting", "code")
    add_command(psub, "retire", "retire a tool with a reason", "code",
                ("--reason", {"required": True, "choices": specs.TOOLING_RETIREMENT_REASONS}),
                ("--notes", _EMPTY))  # fmt: skip
    add_command(psub, "forecast", "project tooling life exhaustion", "code",
                ("--as-of", _REQ))  # fmt: skip
    add_command(psub, "fleet-forecast", "all tools by projected exhaustion",
                ("--as-of", _REQ),
                ("--within-days", {"type": int, "default": 180}))  # fmt: skip
    add_command(psub, "overdue-inspections", "tools owing an inspection", ("--as-of", _REQ))
    add_command(psub, "repair-burden", "repair spend against purchase price")
    add_command(psub, "fleet-costs", "fleet cost per casting and replacement shortlist")
    add_command(psub, "repair-by-kind", "repair spend concentrated by tool kind")
    add_command(psub, "yield", "piece and metal yield by pattern", "--since", "--until")
    add_command(psub, "move", "record a tooling location movement",
                ("--code", _REQ), ("--tooling", _REQ), ("--location", _REQ),
                "--reason", "--moved-on")  # fmt: skip
    add_command(psub, "locate", "current location and movement history", "code")
    add_command(psub, "location-report", "unlocated and stale tools", "--as-of")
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
    if command == "fleet-costs":
        fleet = tooling_costs.fleet_costs(store)
        return fleet, 1 if fleet["replacement_candidates"] else 0
    if command == "repair-by-kind":
        return ok(tooling_costs.repair_burden_by_kind(store))
    if command == "yield":
        return ok(pattern_yield.pattern_yield(store, args.since, args.until))
    if command == "move":
        return ok(
            tooling_locations.move_tooling(
                store,
                config.actor,
                args.code,
                args.tooling,
                args.location,
                reason=args.reason or "",
                moved_on=args.moved_on,
            )
        )
    if command == "locate":
        return ok(tooling_locations.current_location(store, args.code))
    if command == "location-report":
        report = tooling_locations.location_report(store, args.as_of)
        flagged = bool(report["unlocated_active_tools"] or report["stale_locations"])
        return report, 1 if flagged else 0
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
