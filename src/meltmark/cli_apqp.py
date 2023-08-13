"""APQP commands: programmes, deliverables, phase gates, timing
milestones, launch readiness and the overdue/slippage report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import apqp, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Action, Handler, add_command, dispatcher, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store

_GROUP = "apqp"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, _GROUP, "advanced product quality planning", "apqp_command")
    add_command(grp, "programme-add", "open an APQP programme", ("--code", _REQ),
                ("--part", _REQ), ("--customer", _REQ), ("--title", _REQ),
                ("--revision", _EMPTY), ("--owner", _EMPTY), "--sop-on")  # fmt: skip
    add_command(grp, "programme-list", "list APQP programmes",
                ("--status", {"choices": specs.APQP_STATUSES}),
                ("--phase", {"choices": specs.APQP_PHASES}), "--customer")  # fmt: skip
    add_command(grp, "programme-show", "show a programme with phase progress", "code")
    add_command(grp, "programme-set-status", "hold, resume, complete or cancel", "code",
                ("status", {"choices": specs.APQP_STATUSES}))  # fmt: skip
    add_command(grp, "deliverable-add", "add a phase deliverable", ("--code", _REQ),
                ("--programme", _REQ),
                ("--phase", {"required": True, "choices": specs.APQP_PHASES}),
                ("--title", _REQ), ("--owner", _EMPTY), "--due-on")  # fmt: skip
    add_command(grp, "deliverable-list", "list deliverables", "--programme",
                ("--phase", {"choices": specs.APQP_PHASES}),
                ("--status", {"choices": specs.DELIVERABLE_STATUSES}))  # fmt: skip
    add_command(grp, "deliverable-start", "start a pending deliverable", "code")
    add_command(grp, "deliverable-close", "complete or waive a deliverable", "code",
                ("--outcome", {"required": True, "choices": ("complete", "waived")}),
                ("--evidence", _REQ), "--completed-on")  # fmt: skip
    add_command(grp, "gate", "gate-review the current phase", ("--code", _REQ),
                ("--programme", _REQ),
                ("--decision", {"required": True, "choices": specs.GATE_DECISIONS}),
                ("--reviewer", _REQ), "--reviewed-on",
                ("--conditions", _EMPTY))  # fmt: skip
    add_command(grp, "milestone-add", "add a timing-plan milestone", ("--code", _REQ),
                ("--programme", _REQ), ("--title", _REQ), ("--planned-on", _REQ),
                "--forecast-on")  # fmt: skip
    add_command(grp, "milestone-list", "list milestones with slippage", "--programme")
    add_command(grp, "milestone-reforecast", "move a milestone forecast", "code",
                ("--forecast-on", _REQ))  # fmt: skip
    add_command(grp, "milestone-complete", "land a milestone", "code", "--actual-on")
    add_command(grp, "readiness-add", "add a launch readiness item", ("--code", _REQ),
                ("--programme", _REQ),
                ("--area", {"required": True, "choices": specs.READINESS_AREAS}),
                ("--title", _REQ), ("--owner", _EMPTY), "--due-on")  # fmt: skip
    add_command(grp, "readiness-list", "list launch readiness items", "--programme",
                ("--status", {"choices": specs.READINESS_STATUSES}))  # fmt: skip
    add_command(grp, "readiness-close", "mark a readiness item ready or waived", "code",
                ("--outcome", {"required": True, "choices": ("ready", "waived")}),
                ("--evidence", _REQ), "--closed-on")  # fmt: skip
    add_command(grp, "report", "APQP overdue and slippage report", "--as-of")
    return {_GROUP: dispatcher(_ACTIONS, "apqp_command")}


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = apqp.apqp_report(s, a.as_of)
    flagged = bool(report["overdue_deliverables"] or report["slipping_milestones"])
    return report, 1 if flagged else 0


_ACTIONS: dict[str, Action] = {
    "programme-add": lambda s, c, a: ok(
        apqp.create_programme(
            s,
            c.actor,
            a.code,
            a.part,
            a.customer,
            a.title,
            revision=a.revision,
            owner=a.owner,
            sop_on=a.sop_on,
        )
    ),
    "programme-list": lambda s, c, a: ok(
        {"programmes": apqp.list_programmes(s, a.status, a.phase, a.customer)}
    ),
    "programme-show": lambda s, c, a: ok(apqp.programme_detail(s, a.code)),
    "programme-set-status": lambda s, c, a: ok(
        apqp.set_programme_status(s, c.actor, a.code, a.status)
    ),
    "deliverable-add": lambda s, c, a: ok(
        apqp.add_deliverable(
            s, c.actor, a.code, a.programme, a.phase, a.title, owner=a.owner, due_on=a.due_on
        )
    ),
    "deliverable-list": lambda s, c, a: ok(
        {"deliverables": apqp.list_deliverables(s, a.programme, a.phase, a.status)}
    ),
    "deliverable-start": lambda s, c, a: ok(apqp.start_deliverable(s, c.actor, a.code)),
    "deliverable-close": lambda s, c, a: ok(
        apqp.close_deliverable(s, c.actor, a.code, a.outcome, a.evidence, a.completed_on)
    ),
    "gate": lambda s, c, a: ok(
        apqp.record_gate(
            s,
            c.actor,
            a.code,
            a.programme,
            a.decision,
            a.reviewer,
            reviewed_on=a.reviewed_on,
            conditions=a.conditions,
        )
    ),
    "milestone-add": lambda s, c, a: ok(
        apqp.add_milestone(s, c.actor, a.code, a.programme, a.title, a.planned_on, a.forecast_on)
    ),
    "milestone-list": lambda s, c, a: ok({"milestones": apqp.list_milestones(s, a.programme)}),
    "milestone-reforecast": lambda s, c, a: ok(
        apqp.reforecast_milestone(s, c.actor, a.code, a.forecast_on)
    ),
    "milestone-complete": lambda s, c, a: ok(
        apqp.complete_milestone(s, c.actor, a.code, a.actual_on)
    ),
    "readiness-add": lambda s, c, a: ok(
        apqp.add_readiness_item(
            s, c.actor, a.code, a.programme, a.area, a.title, owner=a.owner, due_on=a.due_on
        )
    ),
    "readiness-list": lambda s, c, a: ok(
        {"readiness": apqp.list_readiness(s, a.programme, a.status)}
    ),
    "readiness-close": lambda s, c, a: ok(
        apqp.close_readiness_item(s, c.actor, a.code, a.outcome, a.evidence, a.closed_on)
    ),
    "report": _report,
}
