"""Maintenance plan and work-order commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import maintenance, specs
from meltmark.cli_common import Handler
from meltmark.config import Config
from meltmark.store import Store


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    plan = sub.add_parser("plan-maint", help="preventive maintenance plans")
    psub = plan.add_subparsers(dest="plan_command", required=True)
    add = psub.add_parser("add", help="add a plan with a calendar/heats/lining trigger")
    add.add_argument("--code", required=True)
    add.add_argument("--asset-kind", required=True, choices=specs.ASSET_KINDS)
    add.add_argument("--asset", required=True)
    add.add_argument("--title", required=True)
    add.add_argument("--interval-days", type=int)
    add.add_argument("--interval-heats", type=int)
    add.add_argument("--lining-threshold", type=int)
    add.add_argument("--at", help="ISO timestamp with offset")
    listing = psub.add_parser("list", help="list plans with due state")
    listing.add_argument("--as-of", help="ISO timestamp with offset")
    psub.add_parser("retire", help="retire a plan").add_argument("code")
    generate = psub.add_parser("generate", help="raise work orders for due plans")
    generate.add_argument("--as-of", help="ISO timestamp with offset")

    work = sub.add_parser("work", help="maintenance work orders")
    wsub = work.add_subparsers(dest="work_command", required=True)
    wadd = wsub.add_parser("add", help="raise a work order; breakdowns down the asset")
    wadd.add_argument("--code", required=True)
    wadd.add_argument("--asset-kind", required=True, choices=specs.ASSET_KINDS)
    wadd.add_argument("--asset", required=True)
    wadd.add_argument("--kind", required=True, choices=specs.WORK_ORDER_KINDS)
    wadd.add_argument("--title", required=True)
    wadd.add_argument("--due-at", help="ISO timestamp with offset")
    wadd.add_argument("--notes", default="")
    wsub.add_parser("show", help="show one work order").add_argument("code")
    wlist = wsub.add_parser("list", help="list work orders")
    wlist.add_argument("--status", choices=specs.WORK_ORDER_STATUSES)
    wlist.add_argument("--asset")
    start = wsub.add_parser("start", help="start work; the asset leaves service")
    start.add_argument("code")
    start.add_argument("--at", help="ISO timestamp with offset")
    complete = wsub.add_parser("complete", help="complete work and record downtime")
    complete.add_argument("code")
    complete.add_argument("--downtime-minutes", type=int)
    complete.add_argument("--at", help="ISO timestamp with offset")
    complete.add_argument("--notes", default="")
    wsub.add_parser("cancel", help="cancel a work order").add_argument("code")
    overdue = wsub.add_parser("overdue", help="overdue work and downtime by asset")
    overdue.add_argument("--as-of", help="ISO timestamp with offset")
    relinings = wsub.add_parser("relinings", help="refractory relining records")
    relinings.add_argument("--asset")
    return {"plan-maint": _plan, "work": _work}


def _plan(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.plan_command == "add":
        return (
            maintenance.create_plan(
                store,
                config.actor,
                args.code,
                args.asset_kind,
                args.asset,
                args.title,
                interval_days=args.interval_days,
                interval_heats=args.interval_heats,
                lining_threshold=args.lining_threshold,
                at=args.at,
            ),
            0,
        )
    if args.plan_command == "list":
        return {"maintenance_plans": maintenance.list_plans(store, args.as_of)}, 0
    if args.plan_command == "retire":
        return maintenance.retire_plan(store, config.actor, args.code), 0
    return maintenance.generate_due(store, config.actor, args.as_of), 0


def _work(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.work_command == "add":
        return (
            maintenance.create_work_order(
                store,
                config.actor,
                args.code,
                args.asset_kind,
                args.asset,
                args.kind,
                args.title,
                due_at=args.due_at,
                notes=args.notes,
            ),
            0,
        )
    if args.work_command == "show":
        return maintenance.get_work_order(store, args.code), 0
    if args.work_command == "list":
        return {"work_orders": maintenance.list_work_orders(store, args.status, args.asset)}, 0
    if args.work_command == "start":
        return maintenance.start_work_order(store, config.actor, args.code, at=args.at), 0
    if args.work_command == "complete":
        return (
            maintenance.complete_work_order(
                store,
                config.actor,
                args.code,
                downtime_minutes=args.downtime_minutes,
                at=args.at,
                notes=args.notes,
            ),
            0,
        )
    if args.work_command == "cancel":
        return maintenance.cancel_work_order(store, config.actor, args.code), 0
    if args.work_command == "overdue":
        return maintenance.overdue_report(store, args.as_of), 0
    return {"relinings": maintenance.list_relinings(store, args.asset)}, 0
