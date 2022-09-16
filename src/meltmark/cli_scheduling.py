"""Calendar commands: bookings, reschedules, due-date risk."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import due_risk, scheduling, specs
from meltmark.cli_common import Handler
from meltmark.config import Config
from meltmark.store import Store


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    schedule = sub.add_parser("schedule", help="production calendar bookings")
    schedule_sub = schedule.add_subparsers(dest="schedule_command", required=True)
    book = schedule_sub.add_parser("book", help="book a heat, cycle, pour or maintenance window")
    book.add_argument("--code", required=True)
    book.add_argument("--kind", choices=specs.SCHEDULE_KINDS, required=True)
    book.add_argument("--starts-at", required=True)
    book.add_argument("--ends-at", required=True)
    book.add_argument("--asset-kind", choices=specs.ASSET_KINDS)
    book.add_argument("--asset")
    book.add_argument("--heat")
    book.add_argument("--cycle")
    book.add_argument("--work-order")
    book.add_argument("--title", default="")
    schedule_sub.add_parser("show", help="show one booking with its changes").add_argument("code")
    listing = schedule_sub.add_parser("list", help="calendar entries in a window")
    listing.add_argument("--asset")
    listing.add_argument("--kind", choices=specs.SCHEDULE_KINDS)
    listing.add_argument("--since")
    listing.add_argument("--until")
    move = schedule_sub.add_parser("reschedule", help="move a planned booking, with a reason")
    move.add_argument("code")
    move.add_argument("--starts-at", required=True)
    move.add_argument("--ends-at", required=True)
    move.add_argument("--reason", required=True)
    schedule_sub.add_parser("cancel", help="cancel a planned booking").add_argument("code")
    schedule_sub.add_parser("done", help="mark a booking done").add_argument("code")
    risk = schedule_sub.add_parser("risk", help="due-date risk for open orders")
    risk.add_argument("--as-of", help="YYYY-MM-DD")
    risk.add_argument("--steps-per-day", type=int, default=1)
    risk.add_argument("--melt-lead-days", type=int, default=2)
    return {"schedule": _schedule}


def _schedule(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.schedule_command
    if command == "book":
        return (
            scheduling.book_entry(
                store,
                config.actor,
                args.code,
                args.kind,
                args.starts_at,
                args.ends_at,
                asset_kind=args.asset_kind,
                asset_code=args.asset,
                heat_code=args.heat,
                cycle_code=args.cycle,
                work_order_code=args.work_order,
                title=args.title,
            ),
            0,
        )
    if command == "show":
        return scheduling.get_entry(store, args.code), 0
    if command == "list":
        entries = scheduling.list_entries(store, args.asset, args.kind, args.since, args.until)
        return {"entries": entries}, 0
    if command == "reschedule":
        return (
            scheduling.reschedule_entry(
                store, config.actor, args.code, args.starts_at, args.ends_at, args.reason
            ),
            0,
        )
    if command == "risk":
        return due_risk.due_date_risk(store, args.as_of, args.steps_per_day, args.melt_lead_days), 0
    status = "cancelled" if command == "cancel" else "done"
    return scheduling.set_entry_status(store, config.actor, args.code, status), 0
