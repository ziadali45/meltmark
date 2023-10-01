"""Safe-launch containment commands. The exit defect ceiling is
percent on the command line, basis points in storage."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import containment, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Action, Handler, add_command, dispatcher, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp

_GROUP = "containment"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, _GROUP, "safe-launch containment", "containment_command")
    add_command(grp, "plan-create", "open a containment plan", ("--code", _REQ),
                ("--customer", _REQ), ("--part", _REQ),
                ("--reason", {"required": True, "choices": specs.CONTAINMENT_REASONS}),
                ("--exit-quantity", {"type": int, "required": True}),
                ("--exit-defect-pct", {"default": "0"}),
                "--started-on", "--review-on")  # fmt: skip
    add_command(grp, "inspect", "record a containment inspection", ("--code", _REQ),
                ("--plan", _REQ), ("--quantity", {"type": int, "required": True}),
                ("--defects", {"type": int, "default": 0}),
                ("--escapes", {"type": int, "default": 0}),
                "--inspected-on", ("--inspector", _EMPTY))  # fmt: skip
    add_command(grp, "exit", "exit containment when criteria are met", "code", "--exited-on")
    add_command(grp, "extend", "extend containment with a reason", "code",
                ("--reason", _REQ), ("--review-on", _REQ))  # fmt: skip
    add_command(grp, "show", "show a containment plan", "code")
    add_command(grp, "list", "list containment plans",
                ("--status", {"choices": specs.CONTAINMENT_STATUSES}))  # fmt: skip
    add_command(grp, "report", "open plans, exit-ready and overdue reviews", "--as-of")
    return {_GROUP: dispatcher(_ACTIONS, "containment_command")}


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = containment.containment_report(s, a.as_of)
    return report, 1 if report["review_overdue"] else 0


_ACTIONS: dict[str, Action] = {
    "plan-create": lambda s, c, a: ok(
        containment.create_plan(
            s,
            c.actor,
            a.code,
            a.customer,
            a.part,
            a.reason,
            a.exit_quantity,
            parse_bp(a.exit_defect_pct),
            a.started_on,
            a.review_on,
        )
    ),
    "inspect": lambda s, c, a: ok(
        containment.record_inspection(
            s,
            c.actor,
            a.code,
            a.plan,
            a.quantity,
            a.defects,
            a.escapes,
            a.inspected_on,
            a.inspector,
        )
    ),
    "exit": lambda s, c, a: ok(containment.exit_plan(s, c.actor, a.code, a.exited_on)),
    "extend": lambda s, c, a: ok(
        containment.extend_plan(s, c.actor, a.code, a.reason, a.review_on)
    ),
    "show": lambda s, c, a: ok(containment.get_plan(s, a.code)),
    "list": lambda s, c, a: ok({"plans": containment.list_plans(s, a.status)}),
    "report": _report,
}
