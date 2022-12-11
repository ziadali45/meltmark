"""Core-shop commands: machines, recipes and production."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import core_shop, specs
from meltmark.cli_common import Handler
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp, parse_grams


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    shop = sub.add_parser("core-shop", help="core machines, recipes, production")
    ssub = shop.add_subparsers(dest="core_shop_command", required=True)
    machine = ssub.add_parser("machine-add", help="add a core machine")
    machine.add_argument("--code", required=True)
    machine.add_argument("--name", required=True)
    machine.add_argument("--kind", required=True, choices=specs.CORE_MACHINE_KINDS)
    machine.add_argument("--capacity-per-hour", type=int, default=0)
    machines = ssub.add_parser("machines", help="list core machines")
    machines.add_argument("--status", choices=specs.CORE_MACHINE_STATUSES)
    mstatus = ssub.add_parser("machine-set-status", help="set core machine status")
    mstatus.add_argument("code")
    mstatus.add_argument("status", choices=specs.CORE_MACHINE_STATUSES)
    recipe = ssub.add_parser("recipe-add", help="add a core sand recipe (shares in %)")
    recipe.add_argument("--code", required=True)
    recipe.add_argument("--name", required=True)
    recipe.add_argument("--binder-kind", required=True, choices=specs.BINDER_KINDS)
    recipe.add_argument("--binder-pct", required=True)
    recipe.add_argument("--moisture-pct", default="0")
    recipe.add_argument("--cure-temp-c", type=int)
    recipe.add_argument("--cure-minutes", type=int)
    recipes = ssub.add_parser("recipes", help="list core recipes")
    recipes.add_argument("--status", choices=specs.CORE_RECIPE_STATUSES)
    ssub.add_parser("recipe-retire", help="retire a core recipe").add_argument("code")
    produce = ssub.add_parser("produce", help="record a core production batch")
    produce.add_argument("--code", required=True)
    produce.add_argument("--part", required=True)
    produce.add_argument("--good", required=True, type=int)
    produce.add_argument("--scrap", type=int, default=0)
    produce.add_argument("--on", required=True, dest="produced_on")
    produce.add_argument("--machine")
    produce.add_argument("--recipe")
    produce.add_argument("--core-box")
    produce.add_argument("--sand-kg", default="0")
    ssub.add_parser("production", help="show one production batch").add_argument("code")
    batches = ssub.add_parser("production-list", help="list production batches")
    batches.add_argument("--part")
    batches.add_argument("--machine")
    return {"core-shop": _core_shop}


def _core_shop(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.core_shop_command
    if command == "machine-add":
        return (
            core_shop.create_machine(
                store,
                config.actor,
                args.code,
                args.name,
                args.kind,
                capacity_per_hour=args.capacity_per_hour,
            ),
            0,
        )
    if command == "machines":
        return {"machines": core_shop.list_machines(store, args.status)}, 0
    if command == "machine-set-status":
        return core_shop.set_machine_status(store, config.actor, args.code, args.status), 0
    if command == "recipe-add":
        return (
            core_shop.create_recipe(
                store,
                config.actor,
                args.code,
                args.name,
                args.binder_kind,
                parse_bp(args.binder_pct),
                moisture_bp=parse_bp(args.moisture_pct),
                cure_temp_c=args.cure_temp_c,
                cure_minutes=args.cure_minutes,
            ),
            0,
        )
    if command == "recipes":
        return {"recipes": core_shop.list_recipes(store, args.status)}, 0
    if command == "recipe-retire":
        return core_shop.retire_recipe(store, config.actor, args.code), 0
    if command == "produce":
        return (
            core_shop.record_production(
                store,
                config.actor,
                args.code,
                args.part,
                args.good,
                args.produced_on,
                quantity_scrap=args.scrap,
                machine_code=args.machine,
                recipe_code=args.recipe,
                core_box_code=args.core_box,
                sand_g=parse_grams(args.sand_kg),
            ),
            0,
        )
    if command == "production":
        return core_shop.get_production(store, args.code), 0
    rows = core_shop.list_production(store, args.part, args.machine)
    return {"production": rows}, 0
