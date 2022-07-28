"""Order and heat commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import heats, orders, specs
from meltmark.cli_common import Handler, parse_assignments
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp, parse_cents, parse_grams


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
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

    return {"order": _order, "heat": _heat}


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
