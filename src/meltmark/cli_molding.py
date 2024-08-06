"""Mold and core commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cli_common, cores, mold_yield, molds, specs
from meltmark.cli_common import Action, Handlers, add_command, group_subparsers, ok
from meltmark.cli_common import SubParsers as _MoldSubs
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_grams

_R = cli_common.REQUIRED
_ZERO = {"default": "0"}


def register(
    sub: _MoldSubs,
) -> Handlers:
    """Register mold and core-batch commands."""
    mold = group_subparsers(sub, "mold", "molds and heat allocation", "mold_command")
    add_command(
        mold, "add", "prepare a mold for an order (allowances in kg)",
        ("--code", _R), ("--order", _R), "--pattern",
        ("--cavities", {"type": int}),
        ("--gating-kg", _ZERO), ("--riser-kg", _ZERO),
    )  # fmt: skip
    add_command(mold, "show", "show one mold", "code")
    add_command(
        mold, "list", "list molds",
        ("--status", {"choices": specs.MOLD_STATUSES}), "--order", "--heat",
    )  # fmt: skip
    add_command(
        mold, "allocate", "promise a mold's metal from a heat", "code",
        ("--heat", _R),
    )  # fmt: skip
    add_command(mold, "deallocate", "release a mold's heat allocation", "code")
    add_command(mold, "yield", "mold yield by pattern, worst first")
    add_command(
        mold, "transition", "pour, shake out, close, or scrap a mold", "code",
        ("status", {"choices": specs.MOLD_STATUSES}), "--poured-kg",
    )  # fmt: skip
    core = group_subparsers(sub, "core", "core batches", "core_command")
    add_command(
        core, "add", "make a core batch for a mold (sand/binder kg)",
        ("--code", _R), ("--mold", _R), "--core-box",
        ("--quantity", {"required": True, "type": int}),
        ("--sand-kg", _R), ("--binder-kg", _R),
        ("--binder-kind", {"required": True, "choices": specs.BINDER_KINDS}),
    )  # fmt: skip
    add_command(core, "show", "show one core batch", "code")
    add_command(
        core, "list", "list core batches", "--mold",
        ("--status", {"choices": specs.CORE_STATUSES}),
    )  # fmt: skip
    add_command(
        core, "set-status", "install or scrap a core batch", "code",
        ("status", {"choices": specs.CORE_STATUSES}),
    )  # fmt: skip
    add_command(core, "totals", "sand/binder totals for a mold", "mold")
    return {"mold": _mold, "core": _core}


def _mold(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _MOLD[args.mold_command](store, config, args)


def _core(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _CORE[args.core_command](store, config, args)


def _transition(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    poured = parse_grams(a.poured_kg) if a.poured_kg else None
    return ok(molds.transition_mold(s, c.actor, a.code, a.status, poured))


_MOLD: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        molds.create_mold(
            s,
            c.actor,
            a.code,
            a.order,
            pattern_code=a.pattern,
            cavities=a.cavities,
            gating_g=parse_grams(a.gating_kg),
            riser_g=parse_grams(a.riser_kg),
        )
    ),
    "show": lambda s, c, a: ok(molds.get_mold(s, a.code)),
    "list": lambda s, c, a: ok({"molds": molds.list_molds(s, a.status, a.order, a.heat)}),
    "allocate": lambda s, c, a: ok(molds.allocate_mold(s, c.actor, a.code, a.heat)),
    "deallocate": lambda s, c, a: ok(molds.deallocate_mold(s, c.actor, a.code)),
    "transition": _transition,
    "yield": lambda s, c, a: ok(mold_yield.mold_yield(s)),
}

_CORE: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        cores.create_cores(
            s,
            c.actor,
            a.code,
            a.mold,
            a.quantity,
            parse_grams(a.sand_kg),
            parse_grams(a.binder_kg),
            a.binder_kind,
            core_box_code=a.core_box,
        )
    ),
    "show": lambda s, c, a: ok(cores.get_cores(s, a.code)),
    "list": lambda s, c, a: ok({"cores": cores.list_cores(s, a.mold, a.status)}),
    "set-status": lambda s, c, a: ok(cores.set_core_status(s, c.actor, a.code, a.status)),
    "totals": lambda s, c, a: ok(cores.mold_core_totals(s, a.mold)),
}
