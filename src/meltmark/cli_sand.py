"""Molding sand commands: batches, lab tests, stock events, consumption.
Moisture and clay are percent, green strength kPa, mass kilograms."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cli_common as cc
from meltmark import sand, sand_forecast, sand_trend, specs
from meltmark.cli_common import Actions, Handler, add_command, dispatcher, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp, parse_cents, parse_deci_kpa, parse_grams

_R = cc.REQUIRED
_E = cc.EMPTY_DEFAULT
_PCT = {**_R, "help": "percent"}
_KPA = {**_R, "help": "kPa"}
_INT_R = {"required": True, "type": int}


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, "sand", "molding sand batches, tests and stock", "sand_command")
    add_command(
        grp, "add", "register a batch with its test ranges",
        ("--code", _R), ("--name", _R),
        ("--kind", {"required": True, "choices": specs.SAND_KINDS}),
        ("--moisture-min", _PCT), ("--moisture-max", _PCT),
        ("--permeability-min", _INT_R), ("--permeability-max", _INT_R),
        ("--green-strength-min", _KPA), ("--green-strength-max", _KPA),
        ("--clay-min", _PCT), ("--clay-max", _PCT),
        ("--cost-per-kg", {"default": "0"}),
    )  # fmt: skip
    add_command(grp, "show", "show one batch and its latest test", "code")
    add_command(
        grp, "list", "list sand batches",
        ("--kind", {"choices": specs.SAND_KINDS}),
        ("--status", {"choices": specs.SAND_BATCH_STATUSES}), "--search",
    )  # fmt: skip
    add_command(
        grp, "set-status", "activate, quarantine or retire a batch", "code",
        ("status", {"choices": specs.SAND_BATCH_STATUSES}),
    )  # fmt: skip
    add_command(
        grp, "test-add", "record a lab test for a batch",
        ("--code", _R), ("--batch", _R), ("--moisture", _PCT),
        ("--permeability", _INT_R), ("--green-strength", _KPA),
        ("--clay", _PCT), "--tested-at", ("--notes", _E),
    )  # fmt: skip
    add_command(
        grp, "test-list", "list sand lab tests", "--batch",
        ("--verdict", {"choices": specs.SAND_VERDICTS}),
    )  # fmt: skip
    add_command(
        grp, "event", "prepare, reclaim, discard or adjust stock (kg)",
        ("--code", _R), ("--batch", _R),
        ("--kind", {"required": True, "choices": specs.SAND_EVENT_KINDS}),
        ("--mass-kg", _R), ("--notes", _E),
    )  # fmt: skip
    add_command(
        grp, "consume", "consume sand into a prepared mold (kg)",
        ("--mold", _R), ("--batch", _R), ("--mass-kg", _R),
    )  # fmt: skip
    add_command(grp, "mold-cost", "sand cost recorded for a mold", "mold")
    add_command(
        grp, "cover", "sand stock cover at consumption rate",
        ("--as-of", _R), ("--warn-days", {"type": int, "default": 14}),
    )  # fmt: skip
    add_command(
        grp, "test-health", "test freshness and in-spec rate",
        ("--as-of", _R), ("--stale-days", {"type": int, "default": 7}),
    )  # fmt: skip
    add_command(grp, "trend", "property drift toward limits", "--as-of")
    return {"sand": dispatcher(_ACTIONS, "sand_command")}


def _add(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(sand.create_batch(
        s, c.actor, a.code, a.name, a.kind,
        moisture_bp=(parse_bp(a.moisture_min), parse_bp(a.moisture_max)),
        permeability=(a.permeability_min, a.permeability_max),
        green_strength_dkpa=(
            parse_deci_kpa(a.green_strength_min),
            parse_deci_kpa(a.green_strength_max),
        ),
        clay_bp=(parse_bp(a.clay_min), parse_bp(a.clay_max)),
        cost_cents_per_kg=parse_cents(a.cost_per_kg),
    ))  # fmt: skip


def _test_add(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = sand.record_test(
        s, c.actor, a.code, a.batch, parse_bp(a.moisture), a.permeability,
        parse_deci_kpa(a.green_strength), parse_bp(a.clay),
        tested_at=a.tested_at, notes=a.notes,
    )  # fmt: skip
    return result, 0 if result["verdict"] == "in_spec" else 1


def _cover(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    cover = sand_forecast.stock_cover(s, a.as_of, a.warn_days)
    return cover, 1 if cover["low_cover_count"] else 0


def _health(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    health = sand_forecast.test_health(s, a.as_of, a.stale_days)
    return health, 1 if health["attention_count"] else 0


def _trend(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = sand_trend.sand_trend(s, a.as_of)
    return result, 1 if result["flagged"] else 0


_ACTIONS: Actions = {
    "add": _add,
    "show": lambda s, c, a: ok(sand.get_batch(s, a.code)),
    "list": lambda s, c, a: ok({"sand_batches": sand.list_batches(s, a.kind, a.status, a.search)}),
    "set-status": lambda s, c, a: ok(sand.set_batch_status(s, c.actor, a.code, a.status)),
    "test-add": _test_add,
    "test-list": lambda s, c, a: ok({"sand_tests": sand.list_tests(s, a.batch, a.verdict)}),
    "event": lambda s, c, a: ok(
        sand.record_event(
            s, c.actor, a.code, a.batch, a.kind, parse_grams(a.mass_kg), notes=a.notes
        )
    ),
    "consume": lambda s, c, a: ok(
        sand.consume_for_mold(s, c.actor, a.mold, a.batch, parse_grams(a.mass_kg))
    ),
    "mold-cost": lambda s, c, a: ok(sand.mold_sand_cost(s, a.mold)),
    "cover": _cover,
    "test-health": _health,
    "trend": _trend,
}
