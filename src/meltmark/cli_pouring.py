"""Ladle, pour, and returns commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import ladles, pouring, returns, specs
from meltmark.cli_common import Handler
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_grams


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    ladle = sub.add_parser("ladle", help="ladles, lining life, and preheat")
    ladle_sub = ladle.add_subparsers(dest="ladle_command", required=True)
    ladd = ladle_sub.add_parser("add", help="add a ladle (capacity in kg)")
    ladd.add_argument("--code", required=True)
    ladd.add_argument("--name", required=True)
    ladd.add_argument("--capacity-kg", required=True)
    ladd.add_argument("--lining-limit", type=int)
    ladle_sub.add_parser("list", help="list ladles").add_argument(
        "--status", choices=specs.LADLE_STATUSES
    )
    lstatus = ladle_sub.add_parser("set-status", help="set ladle status")
    lstatus.add_argument("code")
    lstatus.add_argument("status", choices=specs.LADLE_STATUSES)
    preheat = ladle_sub.add_parser("preheat", help="record a ladle preheat")
    preheat.add_argument("code")
    preheat.add_argument("--temp-c", required=True, type=int)
    preheat.add_argument("--at", help="ISO timestamp with offset")

    pour = sub.add_parser("pour", help="pour events linking heat, ladle, and molds")
    pour_sub = pour.add_subparsers(dest="pour_command", required=True)
    pstart = pour_sub.add_parser("start", help="open a pour from a melted heat")
    pstart.add_argument("--code", required=True)
    pstart.add_argument("--heat", required=True)
    pstart.add_argument("--ladle", required=True)
    pstart.add_argument("--temp-c", type=int)
    pstart.add_argument("--at", help="ISO timestamp with offset")
    pour_sub.add_parser("show", help="show one pour with molds and readings").add_argument("code")
    plist = pour_sub.add_parser("list", help="list pours")
    plist.add_argument("--status", choices=specs.POUR_STATUSES)
    plist.add_argument("--heat")
    pmold = pour_sub.add_parser("mold", help="pour the next mold in sequence")
    pmold.add_argument("code")
    pmold.add_argument("--mold", required=True)
    pmold.add_argument("--poured-kg", help="defaults to the mold requirement")
    pmold.add_argument("--temp-c", type=int)
    pmold.add_argument("--at", help="ISO timestamp with offset")
    reading = pour_sub.add_parser("reading", help="record a temperature reading")
    reading.add_argument("code")
    reading.add_argument("--temp-c", required=True, type=int)
    reading.add_argument("--mold")
    reading.add_argument("--at", help="ISO timestamp with offset")
    complete = pour_sub.add_parser("complete", help="finish a pour with leftover metal (kg)")
    complete.add_argument("code")
    complete.add_argument("--leftover-kg", default="0")
    complete.add_argument("--at", help="ISO timestamp with offset")
    pour_sub.add_parser("cancel", help="cancel a pour that poured no molds").add_argument("code")

    ret = sub.add_parser("returns", help="leftover metal available as charge")
    ret_sub = ret.add_subparsers(dest="returns_command", required=True)
    ret_sub.add_parser("list", help="list returns stock by pour").add_argument("--alloy")
    use = ret_sub.add_parser("use", help="charge returns from a pour into a planned heat (kg)")
    use.add_argument("--pour", required=True)
    use.add_argument("--heat", required=True)
    use.add_argument("--mass-kg", required=True)

    return {"ladle": _ladle, "pour": _pour, "returns": _returns}


def _ladle(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.ladle_command == "add":
        return (
            ladles.create_ladle(
                store,
                config.actor,
                args.code,
                args.name,
                parse_grams(args.capacity_kg),
                args.lining_limit,
            ),
            0,
        )
    if args.ladle_command == "list":
        return {"ladles": ladles.list_ladles(store, args.status)}, 0
    if args.ladle_command == "set-status":
        return ladles.set_ladle_status(store, config.actor, args.code, args.status), 0
    return ladles.record_preheat(store, config.actor, args.code, args.temp_c, at=args.at), 0


def _pour(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.pour_command == "start":
        return (
            pouring.start_pour(
                store, config.actor, args.code, args.heat, args.ladle, args.temp_c, at=args.at
            ),
            0,
        )
    if args.pour_command == "show":
        return pouring.get_pour(store, args.code), 0
    if args.pour_command == "list":
        return {"pours": pouring.list_pours(store, args.status, args.heat)}, 0
    if args.pour_command == "mold":
        poured = parse_grams(args.poured_kg) if args.poured_kg else None
        return (
            pouring.pour_mold(
                store, config.actor, args.code, args.mold, poured, args.temp_c, at=args.at
            ),
            0,
        )
    if args.pour_command == "reading":
        return (
            pouring.add_reading(
                store, config.actor, args.code, args.temp_c, mold_code=args.mold, at=args.at
            ),
            0,
        )
    if args.pour_command == "complete":
        return (
            pouring.complete_pour(
                store, config.actor, args.code, parse_grams(args.leftover_kg), at=args.at
            ),
            0,
        )
    return pouring.cancel_pour(store, config.actor, args.code), 0


def _returns(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.returns_command == "list":
        return {"returns": returns.list_returns(store, args.alloy)}, 0
    return (
        returns.use_returns(store, config.actor, args.pour, args.heat, parse_grams(args.mass_kg)),
        0,
    )
