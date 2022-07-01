"""Thin CLI: parse, call the domain, format. Exit codes: 0 answered,
1 negative/partial answer, 2 unusable input or environment. Command groups
register their own parsers and handlers (cli_reference and friends)."""

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from meltmark import (
    __version__,
    audit,
    backup,
    cli_reference,
    exporting,
    heats,
    orders,
    reports,
    specs,
    transfer,
)
from meltmark.cli_common import Handler, parse_assignments
from meltmark.config import Config
from meltmark.errors import MeltmarkError, ValidationError
from meltmark.render import render
from meltmark.store import Store
from meltmark.units import parse_bp, parse_cents, parse_grams

_HANDLERS: dict[str, Handler] = {}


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
    _HANDLERS.update(cli_reference.register(sub))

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

    _HANDLERS.update(
        {
            "init": _init,
            "order": _order,
            "heat": _heat,
            "report": _report,
            "audit": _audit,
            "export": _export,
            "import": _import,
            "backup": _backup,
        }
    )
    return parser


def _init(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    row = store.one("SELECT MAX(version) AS v FROM schema_migrations")
    return {"db": str(config.db_path), "schema_version": row["v"] if row else None}, 0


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
    recipe = {kind: parse_bp(pct) for kind, pct in parse_assignments(args.recipe, "recipe").items()}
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
                payload, exit_code = _HANDLERS[args.command](store, config, args)
            finally:
                store.close()
    except MeltmarkError as exc:
        error = {"error": exc.message, "code": exc.code}
        print(render(error, config.json_output), file=sys.stderr)
        return exc.exit_code
    print(render(payload, config.json_output))
    return exit_code
