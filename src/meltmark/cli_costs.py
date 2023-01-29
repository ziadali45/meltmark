"""Cost commands: standards, rates, roll-ups and margin reports."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cost_rollup, cost_whatif, standard_costs
from meltmark.cli_common import Handler, group_subparsers, parse_bp_assignments
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp, parse_cents


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    gsub = group_subparsers(sub, "cost", "standard costs and cost roll-up", "cost_command")
    standard = gsub.add_parser("standard-add", help="declare a per-casting standard")
    standard.add_argument("--code", required=True)
    standard.add_argument("--part", required=True)
    standard.add_argument("--alloy")
    for component in ("material", "sand", "lab", "labour", "energy", "tooling"):
        standard.add_argument(f"--{component}", default="0")
    standard.add_argument("--overhead-pct", default="0")
    listing = gsub.add_parser("standard-list", help="list standard costs")
    listing.add_argument("--part")
    listing.add_argument("--status", choices=("active", "retired"))
    gsub.add_parser("standard-retire", help="retire a standard").add_argument("code")
    rates = gsub.add_parser("rates-set", help="set lab and overhead rates")
    rates.add_argument("--code", required=True)
    rates.add_argument("--lab-reading", default="0")
    rates.add_argument("--overhead-pct", default="0")
    gsub.add_parser("rates", help="show active cost rates")
    gsub.add_parser("order", help="full cost roll-up for an order").add_argument("code")
    gsub.add_parser("lot", help="allocated cost for a lot").add_argument("code")
    margin = gsub.add_parser("margin", help="margin by customer, alloy or part")
    margin.add_argument("--by", default="customer", choices=("customer", "alloy", "part"))
    gsub.add_parser("variance", help="standard versus actual variance")
    whatif = gsub.add_parser("what-if", help="order cost under component adjustments")
    whatif.add_argument("code")
    whatif.add_argument(
        "--adjust",
        nargs="*",
        default=[],
        help="component=bp pairs, e.g. material_mc=1000",
    )
    sens = gsub.add_parser("sensitivity", help="rank components by cost impact")
    sens.add_argument("code")
    sens.add_argument("--step-bp", type=int, default=1000)
    return {"cost": _cost}


def _cost(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.cost_command
    if command == "standard-add":
        return (
            standard_costs.create_standard_cost(
                store,
                config.actor,
                args.code,
                args.part,
                material_cents=parse_cents(args.material),
                sand_cents=parse_cents(args.sand),
                lab_cents=parse_cents(args.lab),
                labour_cents=parse_cents(args.labour),
                energy_cents=parse_cents(args.energy),
                tooling_cents=parse_cents(args.tooling),
                overhead_bp=parse_bp(args.overhead_pct),
                alloy_code=args.alloy,
            ),
            0,
        )
    if command == "standard-list":
        rows = standard_costs.list_standard_costs(store, args.part, args.status)
        return {"standard_costs": rows}, 0
    if command == "standard-retire":
        return standard_costs.retire_standard_cost(store, config.actor, args.code), 0
    if command == "rates-set":
        return (
            standard_costs.set_cost_rates(
                store,
                config.actor,
                args.code,
                lab_reading_cents=parse_cents(args.lab_reading),
                overhead_bp=parse_bp(args.overhead_pct),
            ),
            0,
        )
    if command == "rates":
        return standard_costs.active_cost_rates(store), 0
    if command == "order":
        return cost_rollup.order_cost(store, args.code), 0
    if command == "lot":
        return cost_rollup.lot_cost(store, args.code), 0
    if command == "margin":
        return cost_rollup.margin_report(store, args.by), 0
    if command == "what-if":
        adjustments = parse_bp_assignments(args.adjust, "adjustment")
        return cost_whatif.scenario(store, args.code, adjustments), 0
    if command == "sensitivity":
        return cost_whatif.sensitivity(store, args.code, step_bp=args.step_bp), 0
    return cost_rollup.variance_report(store), 0
