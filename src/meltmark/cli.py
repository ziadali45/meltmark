"""Thin CLI: parse, call the domain, format. Exit codes: 0 answered,
1 negative/partial answer, 2 unusable input or environment."""

import argparse
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from meltmark import __version__, alloys, customers, specs
from meltmark.config import Config
from meltmark.errors import MeltmarkError, ValidationError
from meltmark.render import render
from meltmark.store import Store
from meltmark.units import parse_bp

Handler = Callable[[Store, Config, argparse.Namespace], tuple[Any, int]]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="meltmark",
        description="Metal casting foundry operations: alloys, patterns, furnaces, "
        "heats, and casting orders.",
    )
    parser.add_argument("--db", default="meltmark.db", help="database path (default meltmark.db)")
    parser.add_argument("--actor", help="who is making the change; required for mutations")
    parser.add_argument("--json", action="store_true", help="emit JSON instead of text")
    parser.add_argument("--version", action="version", version=f"meltmark {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init", help="create the database if needed and report its state")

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
    return parser


def _init(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    row = store.one("SELECT MAX(version) AS v FROM schema_migrations")
    return {"db": str(config.db_path), "schema_version": row["v"] if row else None}, 0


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
    measured: dict[str, int] = {}
    for item in args.measured:
        element, sep, pct = item.partition("=")
        if not sep:
            raise ValidationError(f"measured value must be ELEMENT=PCT, got {item!r}")
        measured[element] = parse_bp(pct)
    result = alloys.check_chemistry(store, args.code, measured)
    return result, 0 if result["passed"] else 1


def _customer(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.customer_command == "add":
        return customers.create_customer(store, config.actor, args.code, args.name, args.contact), 0
    return {"customers": customers.list_customers(store, args.search)}, 0


HANDLERS: dict[str, Handler] = {
    "init": _init,
    "alloy": _alloy,
    "customer": _customer,
}


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = Config(db_path=Path(args.db), actor=args.actor, json_output=args.json)
    try:
        store = Store(config.db_path)
        try:
            payload, exit_code = HANDLERS[args.command](store, config, args)
        finally:
            store.close()
    except MeltmarkError as exc:
        error = {"error": exc.message, "code": exc.code}
        print(render(error, config.json_output), file=sys.stderr)
        return exc.exit_code
    print(render(payload, config.json_output))
    return exit_code
