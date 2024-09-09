"""Layered process audit commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cli_common, lpa, lpa_effectiveness, lpa_scheduling, specs
from meltmark.cli_common import (
    Actions,
    Handlers,
    add_command,
    group_subparsers,
    ok,
)
from meltmark.cli_common import SubParsers as _Subs
from meltmark.cli_common import dispatcher as _dispatch
from meltmark.config import Config
from meltmark.store import Store

_R = cli_common.REQUIRED
_E = cli_common.EMPTY_DEFAULT
_GROUP = "lpa"


def register(
    sub: _Subs,
) -> Handlers:
    """Register the layered process audit group."""
    grp = group_subparsers(sub, _GROUP, "layered process audits", "lpa_command")
    add_command(
        grp, "check", "record a layered audit check",
        ("--code", _R),
        ("--layer", {"required": True, "choices": specs.LPA_LAYERS}),
        ("--area", {"required": True, "choices": specs.AUDIT_AREAS}),
        ("--auditor", _R), "--checked-on",
    )  # fmt: skip
    add_command(
        grp, "list", "list layered audit checks",
        ("--layer", {"choices": specs.LPA_LAYERS}),
        ("--area", {"choices": specs.AUDIT_AREAS}),
    )  # fmt: skip
    add_command(grp, "show", "show a check with items", "code")
    add_command(
        grp, "item", "judge one layered audit item",
        ("--code", _R), ("--check", _R), ("--question", _R),
        ("--result", {"required": True, "choices": specs.LPA_RESULTS}),
        ("--correction", _E),
    )  # fmt: skip
    add_command(grp, "report", "layered audit report", "--as-of")
    add_command(
        grp, "schedule-set", "set an audit schedule for a layer and area",
        ("--code", _R),
        ("--layer", {"required": True, "choices": specs.LPA_LAYERS}),
        ("--area", {"required": True, "choices": specs.AUDIT_AREAS}),
        ("--frequency-days", {"type": int, "required": True}),
        ("--next-due-on", _R), ("--auditor-role", _E),
    )  # fmt: skip
    add_command(
        grp, "schedule-complete", "complete a scheduled audit",
        ("--code", _R), ("--schedule", _R), "--completed-on", ("--check", _E),
    )  # fmt: skip
    add_command(grp, "schedule-deactivate", "deactivate an audit schedule", "code")
    add_command(grp, "due", "audits due or overdue", "--as-of")
    add_command(
        grp, "question-add", "add a standard audit question",
        ("--code", _R),
        ("--layer", {"required": True, "choices": specs.LPA_LAYERS}),
        ("--question", _R),
        ("--area", {"choices": specs.AUDIT_AREAS}),
    )  # fmt: skip
    add_command(
        grp, "question-list", "list standard audit questions",
        ("--layer", {"choices": specs.LPA_LAYERS}),
        ("--area", {"choices": specs.AUDIT_AREAS}),
    )  # fmt: skip
    add_command(grp, "schedule-report", "schedule compliance and escalation", "--as-of")
    add_command(grp, "effectiveness", "do corrections stick; repeat failures")
    add_command(grp, "detection", "findings by layer and area", "--as-of")
    return {_GROUP: _dispatch(_ACTIONS, "lpa_command")}


def _lpa_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = lpa.lpa_report(s, a.as_of)
    return report, 1 if report["layers_without_recent_check"] else 0


def _schedule_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = lpa_scheduling.schedule_report(s, a.as_of)
    return report, 1 if report["escalated"] else 0


def _effectiveness(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = lpa_effectiveness.correction_effectiveness(s)
    return report, 1 if report["currently_failing"] else 0


_ACTIONS: Actions = {
    "check": lambda s, c, a: ok(
        lpa.record_check(
            s,
            c.actor,
            a.code,
            a.layer,
            a.area,
            a.auditor,
            checked_on=a.checked_on,
        )
    ),
    "list": lambda s, c, a: ok({"checks": lpa.list_checks(s, a.layer, a.area)}),
    "show": lambda s, c, a: ok(lpa.get_check(s, a.code)),
    "item": lambda s, c, a: ok(
        lpa.record_item(
            s,
            c.actor,
            a.code,
            a.check,
            a.question,
            a.result,
            correction=a.correction,
        )
    ),
    "report": _lpa_report,
    "schedule-set": lambda s, c, a: ok(
        lpa_scheduling.set_schedule(
            s,
            c.actor,
            a.code,
            a.layer,
            a.area,
            a.frequency_days,
            a.next_due_on,
            a.auditor_role,
        )
    ),
    "schedule-complete": lambda s, c, a: ok(
        lpa_scheduling.complete_schedule(s, c.actor, a.code, a.schedule, a.completed_on, a.check)
    ),
    "schedule-deactivate": lambda s, c, a: ok(
        lpa_scheduling.deactivate_schedule(s, c.actor, a.code)
    ),
    "due": lambda s, c, a: ok({"due": lpa_scheduling.due_schedules(s, a.as_of)}),
    "question-add": lambda s, c, a: ok(
        lpa_scheduling.add_question(s, c.actor, a.code, a.layer, a.question, a.area or "")
    ),
    "question-list": lambda s, c, a: ok(
        {"questions": lpa_scheduling.list_questions(s, a.layer, a.area)}
    ),
    "schedule-report": _schedule_report,
    "effectiveness": _effectiveness,
    "detection": lambda s, c, a: ok(lpa_effectiveness.layer_detection(s, a.as_of)),
}
