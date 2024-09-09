"""Calendar commands: bookings, reschedules, due-date risk."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import due_risk, heat_sequence, melt_shop, scheduling, specs
from meltmark.cli_common import Handler, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    schedule_sub = group_subparsers(
        sub, "schedule", "production calendar bookings", "schedule_command"
    )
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
    sequence = schedule_sub.add_parser(
        "heat-sequence", help="planned heats reordered to cut alloy changeovers"
    )
    sequence.add_argument("--furnace")
    campaign = schedule_sub.add_parser("campaign", help="days to clear a furnace's planned heats")
    campaign.add_argument("--furnace", required=True)
    campaign.add_argument("--heats-per-day", type=int, required=True)
    shop = schedule_sub.add_parser(
        "melt-shop", help="furnace utilisation, unscheduled heats, changeovers"
    )
    shop.add_argument("--since", required=True)
    shop.add_argument("--until", required=True)
    return {"schedule": _schedule}


def _schedule(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.schedule_command
    if command == "book":
        return ok(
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
            )
        )
    if command == "show":
        return ok(scheduling.get_entry(store, args.code))
    if command == "list":
        entries = scheduling.list_entries(store, args.asset, args.kind, args.since, args.until)
        return ok({"entries": entries})
    if command == "reschedule":
        return ok(
            scheduling.reschedule_entry(
                store, config.actor, args.code, args.starts_at, args.ends_at, args.reason
            )
        )
    if command == "risk":
        return ok(
            due_risk.due_date_risk(store, args.as_of, args.steps_per_day, args.melt_lead_days)
        )
    if command == "heat-sequence":
        return ok(heat_sequence.sequence_report(store, args.furnace))
    if command == "campaign":
        plan = heat_sequence.campaign_plan(store, args.furnace, args.heats_per_day)
        return plan, 1 if plan["lining_shortfall"] else 0
    if command == "melt-shop":
        report = melt_shop.melt_shop_report(store, args.since, args.until)
        return report, 1 if report["unscheduled_planned_heats"] else 0
    status = "cancelled" if command == "cancel" else "done"
    return ok(scheduling.set_entry_status(store, config.actor, args.code, status))
