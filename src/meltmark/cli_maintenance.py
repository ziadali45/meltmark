"""Maintenance plan and work-order commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cli_common, maintenance, specs
from meltmark.cli_common import Action, Handlers, SubParsers, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store

_R = cli_common.REQUIRED
_E = cli_common.EMPTY_DEFAULT
_AT = {"help": "ISO timestamp with offset"}
_INT = {"type": int}
_ASSET = {"required": True, "choices": specs.ASSET_KINDS}


def register(
    sub: SubParsers,
) -> Handlers:
    """Register preventive maintenance plan commands."""
    plan = group_subparsers(sub, "plan-maint", "preventive maintenance plans", "plan_command")
    add_command(
        plan, "add", "add a plan with a calendar/heats/lining trigger",
        ("--code", _R), ("--asset-kind", _ASSET), ("--asset", _R),
        ("--title", _R), ("--interval-days", _INT),
        ("--interval-heats", _INT), ("--lining-threshold", _INT),
        ("--at", _AT),
    )  # fmt: skip
    add_command(plan, "list", "list plans with due state", ("--as-of", _AT))
    add_command(plan, "retire", "retire a plan", "code")
    add_command(
        plan, "generate", "raise work orders for due plans", ("--as-of", _AT)
    )  # fmt: skip
    work = group_subparsers(sub, "work", "maintenance work orders", "work_command")
    add_command(
        work, "add", "raise a work order; breakdowns down the asset",
        ("--code", _R), ("--asset-kind", _ASSET), ("--asset", _R),
        ("--kind", {"required": True, "choices": specs.WORK_ORDER_KINDS}),
        ("--title", _R), ("--due-at", _AT), ("--notes", _E),
    )  # fmt: skip
    add_command(work, "show", "show one work order", "code")
    add_command(
        work, "list", "list work orders",
        ("--status", {"choices": specs.WORK_ORDER_STATUSES}), "--asset",
    )  # fmt: skip
    add_command(
        work, "start", "start work; the asset leaves service", "code", ("--at", _AT)
    )  # fmt: skip
    add_command(
        work, "complete", "complete work and record downtime", "code",
        ("--downtime-minutes", _INT), ("--at", _AT), ("--notes", _E),
    )  # fmt: skip
    add_command(work, "cancel", "cancel a work order", "code")
    add_command(
        work, "overdue", "overdue work and downtime by asset", ("--as-of", _AT)
    )  # fmt: skip
    add_command(work, "relinings", "refractory relining records", "--asset")
    return {"plan-maint": _plan, "work": _work}


def _plan(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _PLAN[args.plan_command](store, config, args)


def _work(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _WORK[args.work_command](store, config, args)


_PLAN: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        maintenance.create_plan(
            s,
            c.actor,
            a.code,
            a.asset_kind,
            a.asset,
            a.title,
            interval_days=a.interval_days,
            interval_heats=a.interval_heats,
            lining_threshold=a.lining_threshold,
            at=a.at,
        )
    ),
    "list": lambda s, c, a: ok({"maintenance_plans": maintenance.list_plans(s, a.as_of)}),
    "retire": lambda s, c, a: ok(maintenance.retire_plan(s, c.actor, a.code)),
    "generate": lambda s, c, a: ok(maintenance.generate_due(s, c.actor, a.as_of)),
}

_WORK: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        maintenance.create_work_order(
            s,
            c.actor,
            a.code,
            a.asset_kind,
            a.asset,
            a.kind,
            a.title,
            due_at=a.due_at,
            notes=a.notes,
        )
    ),
    "show": lambda s, c, a: ok(maintenance.get_work_order(s, a.code)),
    "list": lambda s, c, a: ok({"work_orders": maintenance.list_work_orders(s, a.status, a.asset)}),
    "start": lambda s, c, a: ok(maintenance.start_work_order(s, c.actor, a.code, at=a.at)),
    "complete": lambda s, c, a: ok(
        maintenance.complete_work_order(
            s,
            c.actor,
            a.code,
            downtime_minutes=a.downtime_minutes,
            at=a.at,
            notes=a.notes,
        )
    ),
    "cancel": lambda s, c, a: ok(maintenance.cancel_work_order(s, c.actor, a.code)),
    "overdue": lambda s, c, a: ok(maintenance.overdue_report(s, a.as_of)),
    "relinings": lambda s, c, a: ok({"relinings": maintenance.list_relinings(s, a.asset)}),
}
