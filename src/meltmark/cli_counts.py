"""Cycle-count commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import count_adjust, count_schedules, cycle_counts, specs
from meltmark.cli_common import Handler, group_subparsers
from meltmark.config import Config
from meltmark.store import Store


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    gsub = group_subparsers(sub, "count", "cycle counts and inventory accuracy", "count_command")
    create = gsub.add_parser("create", help="schedule a count, snapshot expected")
    create.add_argument("--code", required=True)
    create.add_argument("--kind", required=True, choices=specs.COUNT_KINDS)
    create.add_argument("--scheduled-on", required=True)
    create.add_argument("--notes", default="")
    gsub.add_parser("show", help="show a count session with lines").add_argument("code")
    listing = gsub.add_parser("list", help="list count sessions")
    listing.add_argument("--status", choices=specs.COUNT_SESSION_STATUSES)
    listing.add_argument("--kind", choices=specs.COUNT_KINDS)
    record = gsub.add_parser("record", help="record a counted quantity")
    record.add_argument("code")
    record.add_argument("--item", required=True)
    record.add_argument("--counted", required=True, type=int)
    investigate = gsub.add_parser("investigate", help="record a variance finding")
    investigate.add_argument("code")
    investigate.add_argument("--item", required=True)
    investigate.add_argument("--finding", required=True)
    adjust = gsub.add_parser("adjust", help="apply variance with second-actor approval")
    adjust.add_argument("code")
    adjust.add_argument("--item", required=True)
    adjust.add_argument("--approver", required=True)
    accept = gsub.add_parser("accept", help="accept variance without adjusting")
    accept.add_argument("code")
    accept.add_argument("--item", required=True)
    accept.add_argument("--approver", required=True)
    gsub.add_parser("close", help="close a fully resolved session").add_argument("code")
    accuracy = gsub.add_parser("accuracy", help="inventory accuracy report")
    accuracy.add_argument("--kind", choices=specs.COUNT_KINDS)
    sched = gsub.add_parser("schedule-create", help="create a recurring count schedule")
    sched.add_argument("--code", required=True)
    sched.add_argument("--kind", required=True, choices=specs.COUNT_KINDS)
    sched.add_argument("--interval-days", required=True, type=int)
    sched.add_argument("--first-due-on", required=True)
    sched.add_argument("--notes", default="")
    sched_list = gsub.add_parser("schedule-list", help="list count schedules")
    sched_list.add_argument("--status", choices=("active", "paused"))
    due = gsub.add_parser("schedule-due", help="schedules due by a date")
    due.add_argument("--as-of")
    run = gsub.add_parser("schedule-run", help="run a schedule, creating its session")
    run.add_argument("code")
    run.add_argument("--session-code", required=True)
    run.add_argument("--run-on", required=True)
    status = gsub.add_parser("schedule-status", help="pause or resume a schedule")
    status.add_argument("code")
    status.add_argument("--status", required=True, choices=("active", "paused"))
    return {"count": _count}


def _count(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.count_command
    if command == "create":
        return (
            cycle_counts.create_session(
                store, config.actor, args.code, args.kind, args.scheduled_on, notes=args.notes
            ),
            0,
        )
    if command == "show":
        return cycle_counts.get_session(store, args.code), 0
    if command == "list":
        rows = cycle_counts.list_sessions(store, args.status, args.kind)
        return {"sessions": rows}, 0
    if command == "record":
        return (
            count_adjust.record_count(store, config.actor, args.code, args.item, args.counted),
            0,
        )
    if command == "investigate":
        return (
            count_adjust.investigate(store, config.actor, args.code, args.item, args.finding),
            0,
        )
    if command == "adjust":
        return (
            count_adjust.adjust_line(store, config.actor, args.code, args.item, args.approver),
            0,
        )
    if command == "accept":
        return (
            count_adjust.accept_line(store, config.actor, args.code, args.item, args.approver),
            0,
        )
    if command == "close":
        return count_adjust.close_session(store, config.actor, args.code), 0
    if command == "schedule-create":
        return (
            count_schedules.create_schedule(
                store,
                config.actor,
                args.code,
                args.kind,
                args.interval_days,
                args.first_due_on,
                notes=args.notes,
            ),
            0,
        )
    if command == "schedule-list":
        return {"schedules": count_schedules.list_schedules(store, args.status)}, 0
    if command == "schedule-due":
        return {"schedules": count_schedules.due_schedules(store, args.as_of)}, 0
    if command == "schedule-run":
        return (
            count_schedules.run_schedule(
                store, config.actor, args.code, args.session_code, args.run_on
            ),
            0,
        )
    if command == "schedule-status":
        return (
            count_schedules.set_schedule_status(store, config.actor, args.code, args.status),
            0,
        )
    return count_adjust.accuracy_report(store, args.kind), 0
