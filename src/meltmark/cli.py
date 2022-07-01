"""Thin CLI: parse, call the domain, format. Exit codes: 0 answered,
1 negative/partial answer, 2 unusable input or environment."""

import argparse
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from meltmark import (
    __version__,
    alloys,
    audit,
    backup,
    customers,
    exporting,
    furnaces,
    heats,
    orders,
    reports,
    specs,
    tooling,
    transfer,
)
from meltmark.config import Config
from meltmark.errors import MeltmarkError, ValidationError
from meltmark.render import render
from meltmark.store import Store
from meltmark.units import parse_bp, parse_cents, parse_grams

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

    order = sub.add_parser("order", help="casting orders")
    order_sub = order.add_subparsers(dest="order_command", required=True)
    oadd = order_sub.add_parser("add", help="add an order (weight kg, price USD)")
    oadd.add_argument("--code", required=True)
    oadd.add_argument("--customer", required=True)
    oadd.add_argument("--alloy", required=True)
    oadd.add_argument("--tooling")
    oadd.add_argument("--part", required=True)
    oadd.add_argument("--revision", default="A")
    oadd.add_argument("--quantity", required=True, type=int)
    oadd.add_argument("--casting-weight-kg", required=True)
    oadd.add_argument("--unit-price", required=True)
    oadd.add_argument("--due-date")
    order_sub.add_parser("show", help="show one order").add_argument("code")
    olist = order_sub.add_parser("list", help="list orders")
    olist.add_argument("--status", choices=specs.ORDER_STATUSES)
    olist.add_argument("--search")
    otrans = order_sub.add_parser("transition", help="move an order to a new status")
    otrans.add_argument("code")
    otrans.add_argument("status", choices=specs.ORDER_STATUSES)

    heat = sub.add_parser("heat", help="heats, charge, and pour outcomes")
    heat_sub = heat.add_subparsers(dest="heat_command", required=True)
    hadd = heat_sub.add_parser("add", help="plan a heat on a furnace")
    hadd.add_argument("--code", required=True)
    hadd.add_argument("--furnace", required=True)
    hadd.add_argument("--alloy", required=True)
    heat_sub.add_parser("show", help="show one heat").add_argument("code")
    hlist = heat_sub.add_parser("list", help="list heats")
    hlist.add_argument("--status", choices=specs.HEAT_STATUSES)
    hlist.add_argument("--alloy")
    charge = heat_sub.add_parser("charge-add", help="add charge material (kg, USD per kg)")
    charge.add_argument("code")
    charge.add_argument("--kind", required=True, choices=specs.CHARGE_KINDS)
    charge.add_argument("--description", required=True)
    charge.add_argument("--mass-kg", required=True)
    charge.add_argument("--cost-per-kg", default="0")
    htrans = heat_sub.add_parser("transition", help="melt or cancel a heat")
    htrans.add_argument("code")
    htrans.add_argument("status", choices=specs.HEAT_STATUSES)
    outcome = heat_sub.add_parser("outcome", help="record a pour (kg)")
    outcome.add_argument("code")
    outcome.add_argument("--poured-kg", required=True)
    outcome.add_argument("--good-kg", required=True)
    outcome.add_argument("--returns-kg", required=True)
    plan = heat_sub.add_parser("plan-charge", help="split a target mass by recipe percents")
    plan.add_argument("--total-kg", required=True)
    plan.add_argument("recipe", nargs="+", metavar="KIND=PCT")

    report = sub.add_parser("report", help="aggregation reports")
    report.add_subparsers(dest="report_command", required=True).add_parser(
        "summary", help="counts, open order value, yield by alloy, furnace use"
    )
    audit_parser = sub.add_parser("audit", help="audit trail")
    audit_sub = audit_parser.add_subparsers(dest="audit_command", required=True)
    alist = audit_sub.add_parser("list", help="list audit entries, newest first")
    alist.add_argument("--entity")
    alist.add_argument("--code", dest="entity_code")
    alist.add_argument("--actor-filter", dest="actor_filter")
    alist.add_argument("--limit", type=int, default=100)

    export = sub.add_parser("export", help="export a JSON bundle")
    export.add_argument("--out", help="write to this file instead of stdout")
    imp = sub.add_parser("import", help="import a JSON bundle (partial import exits 1)")
    imp.add_argument("path")
    bak = sub.add_parser("backup", help="back up the database to a new file")
    bak.add_argument("path")
    res = sub.add_parser("restore", help="restore a backup onto the --db path (must not exist)")
    res.add_argument("path")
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


def _order(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.order_command == "add":
        return (
            orders.create_order(
                store,
                config.actor,
                args.code,
                args.customer,
                args.alloy,
                args.part,
                args.quantity,
                parse_grams(args.casting_weight_kg),
                parse_cents(args.unit_price),
                tooling_code=args.tooling,
                revision=args.revision,
                due_date=args.due_date,
            ),
            0,
        )
    if args.order_command == "show":
        return orders.get_order(store, args.code), 0
    if args.order_command == "list":
        return {"orders": orders.list_orders(store, args.status, args.search)}, 0
    return orders.transition(store, config.actor, args.code, args.status), 0


def _heat(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.heat_command == "add":
        return heats.create_heat(store, config.actor, args.code, args.furnace, args.alloy), 0
    if args.heat_command == "show":
        return heats.get_heat(store, args.code), 0
    if args.heat_command == "list":
        return {"heats": heats.list_heats(store, args.status, args.alloy)}, 0
    if args.heat_command == "charge-add":
        return (
            heats.add_charge(
                store,
                config.actor,
                args.code,
                args.kind,
                args.description,
                parse_grams(args.mass_kg),
                parse_cents(args.cost_per_kg),
            ),
            0,
        )
    if args.heat_command == "transition":
        return heats.transition(store, config.actor, args.code, args.status), 0
    if args.heat_command == "outcome":
        return (
            heats.record_outcome(
                store,
                config.actor,
                args.code,
                parse_grams(args.poured_kg),
                parse_grams(args.good_kg),
                parse_grams(args.returns_kg),
            ),
            0,
        )
    recipe: dict[str, int] = {}
    for item in args.recipe:
        kind, sep, pct = item.partition("=")
        if not sep:
            raise ValidationError(f"recipe entry must be KIND=PCT, got {item!r}")
        recipe[kind] = parse_bp(pct)
    return {"plan": heats.plan_charge(parse_grams(args.total_kg), recipe)}, 0


def _report(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return reports.summary(store), 0


def _audit(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    rows = audit.list_audit(store, args.entity, args.entity_code, args.actor_filter, args.limit)
    return {"audit": rows}, 0


def _export(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    bundle = exporting.export_bundle(store)
    if args.out:
        Path(args.out).write_text(json.dumps(bundle, indent=2, sort_keys=True) + "\n")
        return {"path": args.out, "alloys": len(bundle["alloys"])}, 0
    return bundle, 0


def _import(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    try:
        bundle = json.loads(Path(args.path).read_text())
    except OSError as exc:
        raise ValidationError(f"cannot read import file {args.path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValidationError(f"import file is not valid JSON: {exc}") from exc
    result = transfer.import_bundle(store, config.actor, bundle)
    return result, 1 if result["partial"] else 0


def _backup(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return backup.backup(store, Path(args.path)), 0


HANDLERS: dict[str, Handler] = {
    "init": _init,
    "alloy": _alloy,
    "customer": _customer,
    "tooling": _tooling,
    "furnace": _furnace,
    "order": _order,
    "heat": _heat,
    "report": _report,
    "audit": _audit,
    "export": _export,
    "import": _import,
    "backup": _backup,
}


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    config = Config(db_path=Path(args.db), actor=args.actor, json_output=args.json)
    try:
        if args.command == "restore":
            # Restore creates the destination; opening the store first would
            # create an empty database there and make restore refuse.
            payload, exit_code = backup.restore(Path(args.path), config.db_path), 0
        else:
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
