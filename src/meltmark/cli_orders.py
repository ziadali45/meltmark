"""Order and heat commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import (
    charge_mix,
    cli_common,
    heat_sizes,
    heats,
    order_book,
    order_intake,
    orders,
    specs,
)
from meltmark.cli_common import QUANTITY_ARG as _QUANTITY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Handlers, SubParsers, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp, parse_cents, parse_grams


def register(
    sub: SubParsers,
) -> Handlers:
    """Register the order and heat groups."""
    order_sub = group_subparsers(sub, "order", "casting orders", "order_command")
    add_command(order_sub, "add", "add an order (weight kg, price USD)", ("--code", _REQ),
                ("--customer", _REQ), ("--alloy", _REQ), "--tooling", ("--part", _REQ),
                ("--revision", {"default": "A"}),
                _QUANTITY,
                ("--casting-weight-kg", _REQ), ("--unit-price", _REQ), "--due-date")  # fmt: skip
    add_command(order_sub, "show", "show one order", "code")
    add_command(order_sub, "list", "list orders",
                ("--status", {"choices": specs.ORDER_STATUSES}), "--search")  # fmt: skip
    add_command(order_sub, "transition", "move an order to a new status", "code",
                ("status", {"choices": specs.ORDER_STATUSES}))  # fmt: skip
    add_command(order_sub, "book", "order book due-date risk", "--as-of")
    add_command(order_sub, "intake", "monthly order intake castings, mass and value")
    heat_sub = group_subparsers(sub, "heat", "heats, charge, and pour outcomes", "heat_command")
    add_command(heat_sub, "add", "plan a heat on a furnace", ("--code", _REQ),
                ("--furnace", _REQ), ("--alloy", _REQ))  # fmt: skip
    add_command(heat_sub, "show", "show one heat", "code")
    add_command(heat_sub, "list", "list heats",
                ("--status", {"choices": specs.HEAT_STATUSES}), "--alloy")  # fmt: skip
    add_command(heat_sub, "charge-add", "add charge material (kg, USD per kg)", "code",
                ("--kind", {"required": True, "choices": specs.CHARGE_KINDS}),
                ("--description", _REQ), ("--mass-kg", _REQ),
                ("--cost-per-kg", {"default": "0"}))  # fmt: skip
    add_command(heat_sub, "transition", "melt or cancel a heat", "code",
                ("status", {"choices": specs.HEAT_STATUSES}))  # fmt: skip
    add_command(heat_sub, "outcome", "record a pour (kg)", "code",
                ("--poured-kg", _REQ), ("--good-kg", _REQ), ("--returns-kg", _REQ))  # fmt: skip
    add_command(heat_sub, "plan-charge", "split a target mass by recipe percents",
                ("--total-kg", _REQ),
                ("recipe", {"nargs": "+", "metavar": "KIND=PCT"}))  # fmt: skip
    add_command(heat_sub, "charge-mix", "charge mix composition by alloy", "--alloy")
    add_command(heat_sub, "sizes", "heat size distribution by furnace")
    return {"order": _order, "heat": _heat}


def _order(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ORDER_ACTIONS[args.order_command](store, config, args)


def _heat(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _HEAT_ACTIONS[args.heat_command](store, config, args)


def _plan_charge(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    recipe = {
        kind: parse_bp(pct)
        for kind, pct in cli_common.parse_assignments(args.recipe, "recipe").items()
    }
    return ok({"plan": heats.plan_charge(parse_grams(args.total_kg), recipe)})


_ORDER_ACTIONS: Actions = {
    "add": lambda s, c, a: ok(
        orders.create_order(
            s,
            c.actor,
            a.code,
            a.customer,
            a.alloy,
            a.part,
            a.quantity,
            parse_grams(a.casting_weight_kg),
            parse_cents(a.unit_price),
            tooling_code=a.tooling,
            revision=a.revision,
            due_date=a.due_date,
        )
    ),
    "show": lambda s, c, a: ok(orders.get_order(s, a.code)),
    "list": lambda s, c, a: ok({"orders": orders.list_orders(s, a.status, a.search)}),
    "transition": lambda s, c, a: ok(orders.transition(s, c.actor, a.code, a.status)),
    "book": lambda s, c, a: ok(order_book.order_book(s, as_of=a.as_of)),
    "intake": lambda s, c, a: ok(order_intake.order_intake(s)),
}
_HEAT_ACTIONS: Actions = {
    "add": lambda s, c, a: ok(heats.create_heat(s, c.actor, a.code, a.furnace, a.alloy)),
    "show": lambda s, c, a: ok(heats.get_heat(s, a.code)),
    "list": lambda s, c, a: ok({"heats": heats.list_heats(s, a.status, a.alloy)}),
    "charge-add": lambda s, c, a: ok(
        heats.add_charge(
            s,
            c.actor,
            a.code,
            a.kind,
            a.description,
            parse_grams(a.mass_kg),
            parse_cents(a.cost_per_kg),
        )
    ),
    "transition": lambda s, c, a: ok(heats.transition(s, c.actor, a.code, a.status)),
    "outcome": lambda s, c, a: ok(
        heats.record_outcome(
            s,
            c.actor,
            a.code,
            parse_grams(a.poured_kg),
            parse_grams(a.good_kg),
            parse_grams(a.returns_kg),
        )
    ),
    "plan-charge": _plan_charge,
    "charge-mix": lambda s, c, a: ok(charge_mix.charge_mix(s, alloy_code=a.alloy)),
    "sizes": lambda s, c, a: ok(heat_sizes.heat_sizes(s)),
}
