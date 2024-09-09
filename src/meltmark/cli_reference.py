"""Reference-data commands: alloys, customers, tooling, furnaces."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import (
    alloy_mix,
    alloys,
    cli_common,
    customer_concentration,
    customers,
    furnaces,
    specs,
    tooling,
)
from meltmark.cli_common import Action, Handler, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp, parse_grams

_R = cli_common.REQUIRED
_INT = {"type": int}
_INT_R = {"required": True, "type": int}


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    alloy = group_subparsers(sub, "alloy", "alloys and chemistry specifications", "alloy_command")
    add_command(
        alloy, "add", "add an alloy",
        ("--code", _R), ("--name", _R),
        ("--family", {"required": True, "choices": specs.ALLOY_FAMILIES}),
        ("--melt-temp-c", _INT), ("--pour-temp-c", _INT),
    )  # fmt: skip
    add_command(alloy, "show", "show one alloy with its chemistry", "code")
    add_command(
        alloy, "list", "list alloys", "--search",
        ("--family", {"choices": specs.ALLOY_FAMILIES}),
    )  # fmt: skip
    add_command(
        alloy, "set-status", "activate or retire an alloy", "code",
        ("status", {"choices": specs.ALLOY_STATUSES}),
    )  # fmt: skip
    add_command(
        alloy, "chemistry-set", "set one element range (percent)", "code",
        ("--element", _R),
        ("--min", {"required": True, "dest": "min_pct"}),
        ("--max", {"required": True, "dest": "max_pct"}),
        ("--target", {"dest": "target_pct"}),
    )  # fmt: skip
    add_command(
        alloy, "hardness-set", "set the Brinell hardness spec (HB)", "code",
        ("--min-hb", _INT_R), ("--max-hb", _INT_R),
    )  # fmt: skip
    add_command(
        alloy, "chemistry-check", "judge measured percents, e.g. C=3.40 Si=2.00",
        "code", ("measured", {"nargs": "+", "metavar": "ELEMENT=PCT"}),
    )  # fmt: skip
    add_command(alloy, "mix", "melt mix by alloy and family")
    customer = group_subparsers(sub, "customer", "customers", "customer_command")
    add_command(
        customer, "add", "add a customer",
        ("--code", _R), ("--name", _R), ("--contact", cli_common.EMPTY_DEFAULT),
    )  # fmt: skip
    add_command(customer, "list", "list customers", "--search")
    add_command(customer, "concentration", "order book concentration by customer")
    tool = group_subparsers(sub, "tooling", "patterns and core boxes", "tooling_command")
    add_command(
        tool, "add", "add a pattern or core box",
        ("--code", _R),
        ("--kind", {"required": True, "choices": specs.TOOLING_KINDS}),
        ("--name", _R), "--alloy", ("--cavities", {"type": int, "default": 1}),
        ("--material", {"default": "other", "choices": specs.TOOLING_MATERIALS}),
    )  # fmt: skip
    add_command(
        tool, "list", "list tooling",
        ("--kind", {"choices": specs.TOOLING_KINDS}),
        ("--status", {"choices": specs.TOOLING_STATUSES}),
    )  # fmt: skip
    add_command(
        tool, "set-status", "set tooling status", "code",
        ("status", {"choices": specs.TOOLING_STATUSES}),
    )  # fmt: skip
    furnace = group_subparsers(sub, "furnace", "furnaces and lining life", "furnace_command")
    add_command(
        furnace, "add", "add a furnace (capacity in kg)",
        ("--code", _R), ("--name", _R),
        ("--kind", {"required": True, "choices": specs.FURNACE_KINDS}),
        ("--capacity-kg", _R), ("--lining-limit", _INT),
    )  # fmt: skip
    add_command(
        furnace, "list", "list furnaces",
        ("--status", {"choices": specs.FURNACE_STATUSES}),
    )  # fmt: skip
    add_command(
        furnace, "set-status", "set furnace status", "code",
        ("status", {"choices": specs.FURNACE_STATUSES}),
    )  # fmt: skip
    return {
        "alloy": _alloy,
        "customer": _customer,
        "tooling": _tooling,
        "furnace": _furnace,
    }


def _alloy(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ALLOY[args.alloy_command](store, config, args)


def _customer(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _CUSTOMER[args.customer_command](store, config, args)


def _tooling(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _TOOLING[args.tooling_command](store, config, args)


def _furnace(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _FURNACE[args.furnace_command](store, config, args)


def _chemistry_check(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    measured = {
        element: parse_bp(pct)
        for element, pct in cli_common.parse_assignments(a.measured, "measured").items()
    }
    result = alloys.check_chemistry(s, a.code, measured)
    return result, 0 if result["passed"] else 1


_ALLOY: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        alloys.create_alloy(s, c.actor, a.code, a.name, a.family, a.melt_temp_c, a.pour_temp_c)
    ),
    "show": lambda s, c, a: ok(alloys.get_alloy(s, a.code)),
    "mix": lambda s, c, a: ok(alloy_mix.alloy_mix(s)),
    "list": lambda s, c, a: ok({"alloys": alloys.list_alloys(s, a.search, a.family)}),
    "set-status": lambda s, c, a: ok(alloys.set_status(s, c.actor, a.code, a.status)),
    "hardness-set": lambda s, c, a: ok(
        alloys.set_hardness_spec(s, c.actor, a.code, a.min_hb, a.max_hb)
    ),
    "chemistry-set": lambda s, c, a: ok(
        alloys.set_chemistry(
            s,
            c.actor,
            a.code,
            a.element,
            parse_bp(a.min_pct),
            parse_bp(a.max_pct),
            parse_bp(a.target_pct) if a.target_pct else None,
        )
    ),
    "chemistry-check": _chemistry_check,
}

_CUSTOMER: dict[str, Action] = {
    "add": lambda s, c, a: ok(customers.create_customer(s, c.actor, a.code, a.name, a.contact)),
    "list": lambda s, c, a: ok({"customers": customers.list_customers(s, a.search)}),
    "concentration": lambda s, c, a: ok(customer_concentration.customer_concentration(s)),
}

_TOOLING: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        tooling.create_tooling(
            s,
            c.actor,
            a.code,
            a.kind,
            a.name,
            alloy_code=a.alloy,
            cavities=a.cavities,
            material=a.material,
        )
    ),
    "list": lambda s, c, a: ok({"tooling": tooling.list_tooling(s, a.kind, a.status)}),
    "set-status": lambda s, c, a: ok(tooling.set_status(s, c.actor, a.code, a.status)),
}

_FURNACE: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        furnaces.create_furnace(
            s, c.actor, a.code, a.name, a.kind, parse_grams(a.capacity_kg), a.lining_limit
        )
    ),
    "list": lambda s, c, a: ok({"furnaces": furnaces.list_furnaces(s, a.status)}),
    "set-status": lambda s, c, a: ok(furnaces.set_status(s, c.actor, a.code, a.status)),
}
