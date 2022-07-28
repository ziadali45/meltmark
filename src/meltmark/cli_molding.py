"""Mold and core commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cores, molds, specs
from meltmark.cli_common import Handler
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_grams


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    mold = sub.add_parser("mold", help="molds and heat allocation")
    mold_sub = mold.add_subparsers(dest="mold_command", required=True)
    madd = mold_sub.add_parser("add", help="prepare a mold for an order (allowances in kg)")
    madd.add_argument("--code", required=True)
    madd.add_argument("--order", required=True)
    madd.add_argument("--pattern")
    madd.add_argument("--cavities", type=int)
    madd.add_argument("--gating-kg", default="0")
    madd.add_argument("--riser-kg", default="0")
    mold_sub.add_parser("show", help="show one mold").add_argument("code")
    mlist = mold_sub.add_parser("list", help="list molds")
    mlist.add_argument("--status", choices=specs.MOLD_STATUSES)
    mlist.add_argument("--order")
    mlist.add_argument("--heat")
    alloc = mold_sub.add_parser("allocate", help="promise a mold's metal from a heat")
    alloc.add_argument("code")
    alloc.add_argument("--heat", required=True)
    mold_sub.add_parser("deallocate", help="release a mold's heat allocation").add_argument("code")
    mtrans = mold_sub.add_parser("transition", help="pour, shake out, close, or scrap a mold")
    mtrans.add_argument("code")
    mtrans.add_argument("status", choices=specs.MOLD_STATUSES)
    mtrans.add_argument("--poured-kg")

    core = sub.add_parser("core", help="core batches")
    core_sub = core.add_subparsers(dest="core_command", required=True)
    cadd = core_sub.add_parser("add", help="make a core batch for a mold (sand/binder kg)")
    cadd.add_argument("--code", required=True)
    cadd.add_argument("--mold", required=True)
    cadd.add_argument("--core-box")
    cadd.add_argument("--quantity", required=True, type=int)
    cadd.add_argument("--sand-kg", required=True)
    cadd.add_argument("--binder-kg", required=True)
    cadd.add_argument("--binder-kind", required=True, choices=specs.BINDER_KINDS)
    core_sub.add_parser("show", help="show one core batch").add_argument("code")
    clist = core_sub.add_parser("list", help="list core batches")
    clist.add_argument("--mold")
    clist.add_argument("--status", choices=specs.CORE_STATUSES)
    cstatus = core_sub.add_parser("set-status", help="install or scrap a core batch")
    cstatus.add_argument("code")
    cstatus.add_argument("status", choices=specs.CORE_STATUSES)
    core_sub.add_parser("totals", help="sand/binder totals for a mold").add_argument("mold")

    return {"mold": _mold, "core": _core}


def _mold(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.mold_command == "add":
        return (
            molds.create_mold(
                store,
                config.actor,
                args.code,
                args.order,
                pattern_code=args.pattern,
                cavities=args.cavities,
                gating_g=parse_grams(args.gating_kg),
                riser_g=parse_grams(args.riser_kg),
            ),
            0,
        )
    if args.mold_command == "show":
        return molds.get_mold(store, args.code), 0
    if args.mold_command == "list":
        return {"molds": molds.list_molds(store, args.status, args.order, args.heat)}, 0
    if args.mold_command == "allocate":
        return molds.allocate_mold(store, config.actor, args.code, args.heat), 0
    if args.mold_command == "deallocate":
        return molds.deallocate_mold(store, config.actor, args.code), 0
    poured = parse_grams(args.poured_kg) if args.poured_kg else None
    return molds.transition_mold(store, config.actor, args.code, args.status, poured), 0


def _core(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.core_command == "add":
        return (
            cores.create_cores(
                store,
                config.actor,
                args.code,
                args.mold,
                args.quantity,
                parse_grams(args.sand_kg),
                parse_grams(args.binder_kg),
                args.binder_kind,
                core_box_code=args.core_box,
            ),
            0,
        )
    if args.core_command == "show":
        return cores.get_cores(store, args.code), 0
    if args.core_command == "list":
        return {"cores": cores.list_cores(store, args.mold, args.status)}, 0
    if args.core_command == "set-status":
        return cores.set_core_status(store, config.actor, args.code, args.status), 0
    return cores.mold_core_totals(store, args.mold), 0
