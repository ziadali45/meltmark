"""Casting lot and finishing route commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import finishing, lots, route, specs
from meltmark.cli_common import Handlers, SubParsers, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store


def register(
    sub: SubParsers,
) -> Handlers:
    """Register the lot group: shakeout, route steps, finishing."""
    lot_sub = group_subparsers(sub, "lot", "casting lots and finishing route", "lot_command")
    shake = lot_sub.add_parser("shakeout", help="shake out a poured mold into a lot")
    shake.add_argument("--code", required=True)
    shake.add_argument("--mold", required=True)
    shake.add_argument("--good", required=True, type=int)
    shake.add_argument("--scrap", type=int, default=0)
    shake.add_argument("--scrap-reason", choices=specs.REASON_CODES)
    shake.add_argument("--at", help="ISO timestamp with offset")
    lot_sub.add_parser("show", help="show one lot with its route").add_argument("code")
    listing = lot_sub.add_parser("list", help="list lots")
    listing.add_argument("--status", choices=specs.LOT_STATUSES)
    listing.add_argument("--order")
    listing.add_argument("--heat")
    start = lot_sub.add_parser("step-start", help="start the lot's current route step")
    start.add_argument("code")
    start.add_argument("step", choices=specs.ROUTE_STEPS)
    start.add_argument("--at", help="ISO timestamp with offset")
    complete = lot_sub.add_parser("step-complete", help="complete an in-progress route step")
    complete.add_argument("code")
    complete.add_argument("step", choices=specs.ROUTE_STEPS)
    complete.add_argument("--at", help="ISO timestamp with offset")
    complete.add_argument("--duration-minutes", type=int)
    rework = lot_sub.add_parser("rework", help="send a lot back to a completed step")
    rework.add_argument("code")
    rework.add_argument("--step", required=True, choices=specs.ROUTE_STEPS)
    rework.add_argument("--reason", required=True, choices=specs.REASON_CODES)
    scrap = lot_sub.add_parser("scrap", help="scrap castings from a lot during finishing")
    scrap.add_argument("code")
    scrap.add_argument("--quantity", required=True, type=int)
    scrap.add_argument("--reason", required=True, choices=specs.REASON_CODES)
    queue = lot_sub.add_parser("queue", help="finishing queue depth, ageing, bottleneck")
    queue.add_argument("--as-of", help="YYYY-MM-DD")

    return {"lot": _lot}


def _lot(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.lot_command == "shakeout":
        return ok(
            lots.shakeout_lot(
                store,
                config.actor,
                args.code,
                args.mold,
                args.good,
                args.scrap,
                scrap_reason=args.scrap_reason,
                at=args.at,
            )
        )
    if args.lot_command == "show":
        return ok(lots.get_lot(store, args.code))
    if args.lot_command == "list":
        listed = lots.list_lots(
            store, status=args.status, order_code=args.order, heat_code=args.heat
        )
        return ok({"lots": listed})
    if args.lot_command == "step-start":
        return ok(route.start_step(store, config.actor, args.code, args.step, at=args.at))
    if args.lot_command == "step-complete":
        return ok(
            route.complete_step(
                store,
                config.actor,
                args.code,
                args.step,
                at=args.at,
                duration_minutes=args.duration_minutes,
            )
        )
    if args.lot_command == "rework":
        return ok(route.rework_lot(store, config.actor, args.code, args.step, args.reason))
    if args.lot_command == "queue":
        return ok(finishing.finishing_queue(store, args.as_of))
    return ok(route.scrap_from_lot(store, config.actor, args.code, args.quantity, args.reason))
