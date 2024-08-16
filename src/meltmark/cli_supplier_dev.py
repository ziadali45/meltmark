"""Supplier-development commands: plans, visits, improvement
projects, phase-outs and the development report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs
from meltmark import supplier_development as dev
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Handler, add_command, dispatcher, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store

_GROUP = "supplier-dev"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, _GROUP, "supplier development", "supplier_dev_command")
    add_command(grp, "plan-add", "open a development plan", ("--code", _REQ),
                ("--supplier", _REQ), ("--title", _REQ), ("--objective", _EMPTY),
                ("--owner", _EMPTY), "--target-on")  # fmt: skip
    add_command(grp, "plan-list", "list development plans", "--supplier",
                ("--status", {"choices": specs.DEVELOPMENT_PLAN_STATUSES}))  # fmt: skip
    add_command(grp, "plan-set-status", "activate, complete or cancel a plan", "code",
                ("status", {"choices": specs.DEVELOPMENT_PLAN_STATUSES}))  # fmt: skip
    add_command(grp, "visit-record", "record a supplier visit", ("--code", _REQ),
                ("--supplier", _REQ), ("--visited-on", _REQ), ("--visitor", _REQ),
                ("--purpose", {"required": True, "choices": specs.VISIT_PURPOSES}),
                ("--outcome", {"required": True, "choices": specs.VISIT_OUTCOMES}),
                ("--findings", _EMPTY), "--next-visit-on")  # fmt: skip
    add_command(grp, "visit-list", "list supplier visits", "--supplier",
                ("--outcome", {"choices": specs.VISIT_OUTCOMES}))  # fmt: skip
    add_command(grp, "project-add", "add an improvement project", ("--code", _REQ),
                ("--supplier", _REQ), ("--title", _REQ), "--plan",
                ("--baseline", _EMPTY), ("--target", _EMPTY), ("--owner", _EMPTY),
                "--due-on")  # fmt: skip
    add_command(grp, "project-list", "list improvement projects", "--supplier",
                ("--status", {"choices": specs.IMPROVEMENT_STATUSES}))  # fmt: skip
    add_command(grp, "project-set-status", "move an improvement project", "code",
                ("status", {"choices": specs.IMPROVEMENT_STATUSES}),
                ("--result", _EMPTY), "--completed-on")  # fmt: skip
    add_command(grp, "phase-out-start", "start phasing a supplier out", ("--code", _REQ),
                ("--supplier", _REQ),
                ("--reason", {"required": True, "choices": specs.PHASE_OUT_REASONS}),
                "--notice-on", "--last-order-on", ("--replacement", _EMPTY),
                ("--stock-cover-days", {"type": int}), ("--notes", _EMPTY))  # fmt: skip
    add_command(grp, "phase-out-set-status", "move a phase-out", "code",
                ("status", {"choices": specs.PHASE_OUT_STATUSES}), "--as-of")  # fmt: skip
    add_command(grp, "report", "supplier development report", "--as-of")
    return {_GROUP: dispatcher(_ACTIONS, "supplier_dev_command")}


def _supplier_dev_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = dev.development_report(s, a.as_of)
    flagged = bool(report["latest_visit_negative"] or report["overdue_projects"])
    return report, 1 if flagged else 0


_ACTIONS: Actions = {
    "plan-add": lambda s, c, a: ok(
        dev.create_plan(
            s,
            c.actor,
            a.code,
            a.supplier,
            a.title,
            objective=a.objective,
            owner=a.owner,
            target_on=a.target_on,
        )
    ),
    "plan-list": lambda s, c, a: ok({"plans": dev.list_plans(s, a.supplier, a.status)}),
    "plan-set-status": lambda s, c, a: ok(dev.set_plan_status(s, c.actor, a.code, a.status)),
    "visit-record": lambda s, c, a: ok(
        dev.record_visit(
            s,
            c.actor,
            a.code,
            a.supplier,
            a.visited_on,
            a.visitor,
            a.purpose,
            a.outcome,
            findings=a.findings,
            next_visit_on=a.next_visit_on,
        )
    ),
    "visit-list": lambda s, c, a: ok({"visits": dev.list_visits(s, a.supplier, a.outcome)}),
    "project-add": lambda s, c, a: ok(
        dev.add_project(
            s,
            c.actor,
            a.code,
            a.supplier,
            a.title,
            plan_code=a.plan,
            baseline=a.baseline,
            target=a.target,
            owner=a.owner,
            due_on=a.due_on,
        )
    ),
    "project-list": lambda s, c, a: ok({"projects": dev.list_projects(s, a.supplier, a.status)}),
    "project-set-status": lambda s, c, a: ok(
        dev.set_project_status(
            s, c.actor, a.code, a.status, result=a.result, completed_on=a.completed_on
        )
    ),
    "phase-out-start": lambda s, c, a: ok(
        dev.start_phase_out(
            s,
            c.actor,
            a.code,
            a.supplier,
            a.reason,
            notice_on=a.notice_on,
            last_order_on=a.last_order_on,
            replacement_supplier_code=a.replacement,
            stock_cover_days=a.stock_cover_days,
            notes=a.notes,
        )
    ),
    "phase-out-set-status": lambda s, c, a: ok(
        dev.set_phase_out_status(s, c.actor, a.code, a.status, a.as_of)
    ),
    "report": _supplier_dev_report,
}
