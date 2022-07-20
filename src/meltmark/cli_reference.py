"""Reference-data commands: alloys, customers, tooling, furnaces."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import alloys, customers, furnaces, specs, tooling
from meltmark.cli_common import Handler, parse_assignments
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp, parse_grams


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    alloy = sub.add_parser("alloy", help="alloys and chemistry specifications")
    alloy_sub = alloy.add_subparsers(dest="alloy_command", required=True)
    add = alloy_sub.add_parser("add", help="add an alloy")
    add.add_argument("--code", required=True)
    add.add_argument("--name", required=True)
    add.add_argument("--family", required=True, choices=specs.ALLOY_FAMILIES)
    add.add_argument("--melt-temp-c", type=int)
    add.add_argument("--pour-temp-c", type=int)
    show = alloy_sub.add_parser("show", help="show one alloy with its chemistry")
    show.add_argument("code")
    listing = alloy_sub.add_parser("list", help="list alloys")
    listing.add_argument("--search")
    listing.add_argument("--family", choices=specs.ALLOY_FAMILIES)
    status = alloy_sub.add_parser("set-status", help="activate or retire an alloy")
    status.add_argument("code")
    status.add_argument("status", choices=specs.ALLOY_STATUSES)
    chem = alloy_sub.add_parser("chemistry-set", help="set one element range (percent)")
    chem.add_argument("code")
    chem.add_argument("--element", required=True)
    chem.add_argument("--min", required=True, dest="min_pct")
    chem.add_argument("--max", required=True, dest="max_pct")
    chem.add_argument("--target", dest="target_pct")
    hardness = alloy_sub.add_parser("hardness-set", help="set the Brinell hardness spec (HB)")
    hardness.add_argument("code")
    hardness.add_argument("--min-hb", required=True, type=int)
    hardness.add_argument("--max-hb", required=True, type=int)
    check = alloy_sub.add_parser(
        "chemistry-check", help="judge measured percents, e.g. C=3.40 Si=2.00"
    )
    check.add_argument("code")
    check.add_argument("measured", nargs="+", metavar="ELEMENT=PCT")

    customer = sub.add_parser("customer", help="customers")
    customer_sub = customer.add_subparsers(dest="customer_command", required=True)
    cadd = customer_sub.add_parser("add", help="add a customer")
    cadd.add_argument("--code", required=True)
    cadd.add_argument("--name", required=True)
    cadd.add_argument("--contact", default="")
    customer_sub.add_parser("list", help="list customers").add_argument("--search")

    tool = sub.add_parser("tooling", help="patterns and core boxes")
    tool_sub = tool.add_subparsers(dest="tooling_command", required=True)
    tadd = tool_sub.add_parser("add", help="add a pattern or core box")
    tadd.add_argument("--code", required=True)
    tadd.add_argument("--kind", required=True, choices=specs.TOOLING_KINDS)
    tadd.add_argument("--name", required=True)
    tadd.add_argument("--alloy")
    tadd.add_argument("--cavities", type=int, default=1)
    tadd.add_argument("--material", default="other", choices=specs.TOOLING_MATERIALS)
    tlist = tool_sub.add_parser("list", help="list tooling")
    tlist.add_argument("--kind", choices=specs.TOOLING_KINDS)
    tlist.add_argument("--status", choices=specs.TOOLING_STATUSES)
    tstatus = tool_sub.add_parser("set-status", help="set tooling status")
    tstatus.add_argument("code")
    tstatus.add_argument("status", choices=specs.TOOLING_STATUSES)

    furnace = sub.add_parser("furnace", help="furnaces and lining life")
    furnace_sub = furnace.add_subparsers(dest="furnace_command", required=True)
    fadd = furnace_sub.add_parser("add", help="add a furnace (capacity in kg)")
    fadd.add_argument("--code", required=True)
    fadd.add_argument("--name", required=True)
    fadd.add_argument("--kind", required=True, choices=specs.FURNACE_KINDS)
    fadd.add_argument("--capacity-kg", required=True)
    fadd.add_argument("--lining-limit", type=int)
    furnace_sub.add_parser("list", help="list furnaces").add_argument(
        "--status", choices=specs.FURNACE_STATUSES
    )
    fstatus = furnace_sub.add_parser("set-status", help="set furnace status")
    fstatus.add_argument("code")
    fstatus.add_argument("status", choices=specs.FURNACE_STATUSES)

    return {
        "alloy": _alloy,
        "customer": _customer,
        "tooling": _tooling,
        "furnace": _furnace,
    }


def _alloy(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.alloy_command == "add":
        return (
            alloys.create_alloy(
                store,
                config.actor,
                args.code,
                args.name,
                args.family,
                args.melt_temp_c,
                args.pour_temp_c,
            ),
            0,
        )
    if args.alloy_command == "show":
        return alloys.get_alloy(store, args.code), 0
    if args.alloy_command == "list":
        return {"alloys": alloys.list_alloys(store, args.search, args.family)}, 0
    if args.alloy_command == "set-status":
        return alloys.set_status(store, config.actor, args.code, args.status), 0
    if args.alloy_command == "hardness-set":
        return (
            alloys.set_hardness_spec(store, config.actor, args.code, args.min_hb, args.max_hb),
            0,
        )
    if args.alloy_command == "chemistry-set":
        return (
            alloys.set_chemistry(
                store,
                config.actor,
                args.code,
                args.element,
                parse_bp(args.min_pct),
                parse_bp(args.max_pct),
                parse_bp(args.target_pct) if args.target_pct else None,
            ),
            0,
        )
    measured = {
        element: parse_bp(pct)
        for element, pct in parse_assignments(args.measured, "measured").items()
    }
    result = alloys.check_chemistry(store, args.code, measured)
    return result, 0 if result["passed"] else 1


def _customer(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.customer_command == "add":
        return customers.create_customer(store, config.actor, args.code, args.name, args.contact), 0
    return {"customers": customers.list_customers(store, args.search)}, 0


def _tooling(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.tooling_command == "add":
        return (
            tooling.create_tooling(
                store,
                config.actor,
                args.code,
                args.kind,
                args.name,
                alloy_code=args.alloy,
                cavities=args.cavities,
                material=args.material,
            ),
            0,
        )
    if args.tooling_command == "list":
        return {"tooling": tooling.list_tooling(store, args.kind, args.status)}, 0
    return tooling.set_status(store, config.actor, args.code, args.status), 0


def _furnace(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.furnace_command == "add":
        return (
            furnaces.create_furnace(
                store,
                config.actor,
                args.code,
                args.name,
                args.kind,
                parse_grams(args.capacity_kg),
                args.lining_limit,
            ),
            0,
        )
    if args.furnace_command == "list":
        return {"furnaces": furnaces.list_furnaces(store, args.status)}, 0
    return furnaces.set_status(store, config.actor, args.code, args.status), 0
