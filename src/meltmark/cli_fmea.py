"""FMEA and control-plan commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import fmea, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions as _Actions
from meltmark.cli_common import Config, Handlers, Store, SubParsers, add_command
from meltmark.cli_common import dispatcher as _dispatch
from meltmark.cli_common import group_subparsers as group_subparsers
from meltmark.cli_common import ok as ok

_GROUP = "fmea"
_SCORE: dict[str, Any] = {"required": True, "type": int}


def register(
    sub: SubParsers,
) -> Handlers:
    """Register the FMEA group: failure modes, actions, control plans."""
    grp = group_subparsers(sub, _GROUP, "process FMEA and control plans", "fmea_command")
    add_command(grp, "study-add", "draft an FMEA study", ("--code", _REQ),
                ("--part", _REQ), ("--title", _REQ), ("--revision", _EMPTY),
                ("--owner", _EMPTY))  # fmt: skip
    add_command(grp, "study-list", "list FMEA studies", "--part",
                ("--status", {"choices": specs.FMEA_STATUSES}))  # fmt: skip
    add_command(grp, "study-show", "show a study with scored items", "code")
    add_command(grp, "item-add", "add a scored failure mode", ("--code", _REQ),
                ("--study", _REQ), ("--step", _REQ), ("--failure-mode", _REQ),
                ("--effect", _REQ), ("--cause", _REQ),
                ("--severity", _SCORE), ("--occurrence", _SCORE),
                ("--detection", _SCORE),
                ("--prevention-control", _EMPTY), ("--detection-control", _EMPTY),
                ("--action", _EMPTY), ("--action-owner", _EMPTY),
                "--action-due-on")  # fmt: skip
    add_command(grp, "action-close", "close an action with revised scores", "code",
                ("--severity", _SCORE), ("--occurrence", _SCORE),
                ("--detection", _SCORE))  # fmt: skip
    add_command(grp, "study-approve", "approve an FMEA study", "code",
                ("--approved-by", _REQ), "--approved-on")  # fmt: skip
    add_command(grp, "report", "open and overdue FMEA actions", "--as-of")
    add_command(grp, "plan-add", "draft a control plan", ("--code", _REQ),
                ("--part", _REQ), ("--title", _REQ), ("--revision", _EMPTY),
                ("--owner", _EMPTY))  # fmt: skip
    add_command(grp, "plan-list", "list control plans", "--part",
                ("--status", {"choices": specs.CONTROL_PLAN_STATUSES}))  # fmt: skip
    add_command(grp, "plan-show", "show a control plan with lines", "code")
    add_command(grp, "line-add", "add a control-plan line", ("--code", _REQ),
                ("--plan", _REQ), ("--step", _REQ), ("--characteristic", _REQ),
                ("--specification", _REQ),
                ("--method", {"required": True, "choices": specs.CONTROL_METHODS}),
                ("--sample-size", {"type": int, "default": 1}),
                ("--frequency", _EMPTY),
                ("--reaction-plan", {"default": "stop_and_contain",
                                     "choices": specs.REACTION_PLANS}),
                "--fmea-item")  # fmt: skip
    add_command(grp, "plan-approve", "approve a control plan", "code",
                ("--approved-by", _REQ), "--approved-on")  # fmt: skip
    add_command(grp, "coverage", "high-priority items without control lines", "part")
    return {_GROUP: _dispatch(_ACTIONS, "fmea_command")}


def _report(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    report = fmea.fmea_report(store, args.as_of)
    return report, 1 if report["overdue_actions"] else 0


def _coverage(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    coverage = fmea.control_coverage(store, args.part)
    return coverage, 1 if coverage["uncovered"] else 0


_ACTIONS: _Actions = {
    "study-add": lambda s, c, a: ok(
        fmea.create_study(s, c.actor, a.code, a.part, a.title, revision=a.revision, owner=a.owner)
    ),
    "study-list": lambda s, c, a: ok({"studies": fmea.list_studies(s, a.part, a.status)}),
    "study-show": lambda s, c, a: ok(fmea.get_study(s, a.code)),
    "item-add": lambda s, c, a: ok(
        fmea.add_item(
            s,
            c.actor,
            a.code,
            a.study,
            a.step,
            a.failure_mode,
            a.effect,
            a.cause,
            a.severity,
            a.occurrence,
            a.detection,
            prevention_control=a.prevention_control,
            detection_control=a.detection_control,
            recommended_action=a.action,
            action_owner=a.action_owner,
            action_due_on=a.action_due_on,
        )
    ),
    "action-close": lambda s, c, a: ok(
        fmea.close_action(s, c.actor, a.code, a.severity, a.occurrence, a.detection)
    ),
    "study-approve": lambda s, c, a: ok(
        fmea.approve_study(s, c.actor, a.code, a.approved_by, approved_on=a.approved_on)
    ),
    "report": _report,
    "plan-add": lambda s, c, a: ok(
        fmea.create_control_plan(
            s, c.actor, a.code, a.part, a.title, revision=a.revision, owner=a.owner
        )
    ),
    "plan-list": lambda s, c, a: ok({"plans": fmea.list_control_plans(s, a.part, a.status)}),
    "plan-show": lambda s, c, a: ok(fmea.get_control_plan(s, a.code)),
    "line-add": lambda s, c, a: ok(
        fmea.add_control_line(
            s,
            c.actor,
            a.code,
            a.plan,
            a.step,
            a.characteristic,
            a.specification,
            a.method,
            sample_size=a.sample_size,
            frequency=a.frequency,
            reaction_plan=a.reaction_plan,
            fmea_item_code=a.fmea_item,
        )
    ),
    "plan-approve": lambda s, c, a: ok(
        fmea.approve_control_plan(s, c.actor, a.code, a.approved_by, approved_on=a.approved_on)
    ),
    "coverage": _coverage,
}
