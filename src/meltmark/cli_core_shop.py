"""Core-shop commands: machines, recipes and production."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import core_capacity, core_forecast, core_inventory, core_shop, core_trend, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Handlers, SubParsers, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp, parse_grams


def register(
    sub: SubParsers,
) -> Handlers:
    ssub = group_subparsers(
        sub, "core-shop", "core machines, recipes, production", "core_shop_command"
    )
    add_command(ssub, "machine-add", "add a core machine", ("--code", _REQ), ("--name", _REQ),
                ("--kind", {"required": True, "choices": specs.CORE_MACHINE_KINDS}),
                ("--capacity-per-hour", {"type": int, "default": 0}))  # fmt: skip
    add_command(ssub, "machines", "list core machines",
                ("--status", {"choices": specs.CORE_MACHINE_STATUSES}))  # fmt: skip
    add_command(ssub, "machine-set-status", "set core machine status", "code",
                ("status", {"choices": specs.CORE_MACHINE_STATUSES}))  # fmt: skip
    add_command(ssub, "recipe-add", "add a core sand recipe (shares in %)", ("--code", _REQ),
                ("--name", _REQ),
                ("--binder-kind", {"required": True, "choices": specs.BINDER_KINDS}),
                ("--binder-pct", _REQ), ("--moisture-pct", {"default": "0"}),
                ("--cure-temp-c", {"type": int}),
                ("--cure-minutes", {"type": int}))  # fmt: skip
    add_command(ssub, "recipes", "list core recipes",
                ("--status", {"choices": specs.CORE_RECIPE_STATUSES}))  # fmt: skip
    add_command(ssub, "recipe-retire", "retire a core recipe", "code")
    add_command(ssub, "produce", "record a core production batch", ("--code", _REQ),
                ("--part", _REQ), ("--good", {"required": True, "type": int}),
                ("--scrap", {"type": int, "default": 0}),
                ("--on", {"required": True, "dest": "produced_on"}),
                "--machine", "--recipe", "--core-box",
                ("--sand-kg", {"default": "0"}))  # fmt: skip
    add_command(ssub, "production", "show one production batch", "code")
    add_command(ssub, "production-list", "list production batches", "--part", "--machine")
    add_command(ssub, "defect", "classify scrap cores by reason", ("--code", _REQ),
                ("--production", _REQ),
                ("--reason", {"required": True, "choices": specs.CORE_DEFECT_REASONS}),
                ("--quantity", {"required": True, "type": int}),
                ("--notes", _EMPTY))  # fmt: skip
    add_command(ssub, "defects", "core defect report by reason", "--part")
    add_command(ssub, "inventory", "cores on hand by part", "--part")
    add_command(ssub, "issue", "issue cores into a prepared mold", ("--code", _REQ),
                ("--part", _REQ), ("--mold", _REQ),
                ("--quantity", {"required": True, "type": int}),
                ("--on", {"required": True, "dest": "issued_on"}))  # fmt: skip
    add_command(ssub, "check", "core-to-mold assembly check", ("--code", _REQ),
                ("--mold", _REQ), ("--required", {"required": True, "type": int}),
                ("--found", {"required": True, "type": int}),
                ("--on", {"required": True, "dest": "checked_on"}),
                ("--part", _EMPTY))  # fmt: skip
    add_command(ssub, "checks", "list assembly checks", "--mold",
                ("--verdict", {"choices": ("pass", "fail")}))  # fmt: skip
    add_command(ssub, "cover", "core stock cover at issue rate", ("--as-of", _REQ),
                ("--warn-days", {"type": int, "default": 7}))  # fmt: skip
    add_command(ssub, "yield-by", "core yield by machine or recipe",
                ("--by", {"required": True, "choices": ("machine", "recipe"),
                          "dest": "dimension"}))  # fmt: skip
    add_command(ssub, "pass-rate", "assembly check pass rate by part")
    add_command(ssub, "capacity", "yield-adjusted capacity against demanded cores",
                ("--demand", {"required": True, "type": int}),
                ("--shift-hours", {"type": int, "default": 8}),
                ("--shifts", {"type": int, "default": 1}))  # fmt: skip
    add_command(ssub, "demand", "core demand implied by open orders",
                ("--cores-per-casting", {"type": int, "default": 1}))  # fmt: skip
    add_command(ssub, "trend", "monthly core production, scrap and sand trend")
    return {"core-shop": _core_shop}


def _core_shop(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.core_shop_command
    if command == "machine-add":
        return ok(
            core_shop.create_machine(
                store,
                config.actor,
                args.code,
                args.name,
                args.kind,
                capacity_per_hour=args.capacity_per_hour,
            )
        )
    if command == "machines":
        return ok({"machines": core_shop.list_machines(store, args.status)})
    if command == "machine-set-status":
        return ok(core_shop.set_machine_status(store, config.actor, args.code, args.status))
    if command == "recipe-add":
        return ok(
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
            )
        )
    if command == "recipes":
        return ok({"recipes": core_shop.list_recipes(store, args.status)})
    if command == "recipe-retire":
        return ok(core_shop.retire_recipe(store, config.actor, args.code))
    if command == "produce":
        return ok(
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
            )
        )
    if command == "production":
        return ok(core_shop.get_production(store, args.code))
    if command == "production-list":
        return ok({"production": core_shop.list_production(store, args.part, args.machine)})
    if command == "defect":
        return ok(
            core_inventory.record_defect(
                store,
                config.actor,
                args.code,
                args.production,
                args.reason,
                args.quantity,
                notes=args.notes,
            )
        )
    if command == "defects":
        return ok(core_inventory.defect_report(store, args.part))
    if command == "inventory":
        return ok({"inventory": core_inventory.core_inventory(store, args.part)})
    if command == "issue":
        return ok(
            core_inventory.issue_cores(
                store, config.actor, args.code, args.part, args.mold, args.quantity, args.issued_on
            )
        )
    if command == "check":
        result = core_inventory.assembly_check(
            store,
            config.actor,
            args.code,
            args.mold,
            args.required,
            args.found,
            args.checked_on,
            part_number=args.part,
        )
        return result, 0 if result["verdict"] == "pass" else 1
    if command == "checks":
        return ok({"checks": core_inventory.list_assembly_checks(store, args.mold, args.verdict)})
    if command == "cover":
        cover = core_forecast.stock_cover(store, args.as_of, args.warn_days)
        return cover, 1 if cover["low_cover_count"] else 0
    if command == "yield-by":
        return ok(core_forecast.yield_by(store, args.dimension))
    if command == "capacity":
        plan = core_capacity.capacity_plan(store, args.demand, args.shift_hours, args.shifts)
        return plan, 0 if plan["meets_demand"] else 1
    if command == "demand":
        return ok(core_capacity.demand_from_orders(store, args.cores_per_casting))
    if command == "trend":
        return ok(core_trend.core_trend(store))
    return ok(core_forecast.assembly_pass_rate(store))
