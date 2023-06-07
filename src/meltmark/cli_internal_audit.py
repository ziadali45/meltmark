"""Internal audit programme commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import internal_audit, specs
from meltmark.cli_common import (
    EMPTY_DEFAULT,
    REQUIRED,
    Action,
    Handler,
    add_command,
    group_subparsers,
    ok,
)
from meltmark.config import Config
from meltmark.store import Store

_R = REQUIRED
_E = EMPTY_DEFAULT
_GROUP = "internal-audit"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, _GROUP, "internal audit programme", "internal_audit_command")
    add_command(
        grp, "schedule", "schedule an internal audit",
        ("--code", _R),
        ("--area", {"required": True, "choices": specs.AUDIT_AREAS}),
        ("--title", _R), ("--auditor", _R), ("--scheduled-on", _R),
        ("--auditee", _E), ("--scope", _E),
    )  # fmt: skip
    add_command(
        grp, "list", "list internal audits",
        ("--area", {"choices": specs.AUDIT_AREAS}),
        ("--status", {"choices": specs.AUDIT_STATUSES}),
    )  # fmt: skip
    add_command(grp, "show", "show an audit with findings", "code")
    add_command(grp, "start", "start a scheduled audit", "code")
    add_command(
        grp, "finding", "record an audit finding",
        ("--code", _R), ("--audit", _R),
        ("--grade", {"required": True, "choices": specs.FINDING_GRADES}),
        ("--description", _R), ("--clause", _E), ("--evidence", _E),
        ("--action", _E), ("--owner", _E), "--due-on",
    )  # fmt: skip
    add_command(grp, "complete", "complete an audit", "code", "--completed-on")
    add_command(
        grp, "verify", "verify a finding closed", "code",
        ("--verified-by", _R), "--verified-on",
    )  # fmt: skip
    add_command(grp, "report", "audit programme report", "--as-of")
    add_command(grp, "next", "next scheduled audit per area", "--as-of")
    return {_GROUP: _dispatch}


def _dispatch(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.internal_audit_command](store, config, args)


def _schedule(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(internal_audit.schedule_audit(
        s, c.actor, a.code, a.area, a.title, a.auditor, a.scheduled_on,
        auditee=a.auditee, scope=a.scope,
    ))  # fmt: skip


def _finding(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(internal_audit.add_finding(
        s, c.actor, a.code, a.audit, a.grade, a.description,
        clause=a.clause, evidence=a.evidence, action=a.action,
        owner=a.owner, due_on=a.due_on,
    ))  # fmt: skip


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = internal_audit.audit_report(s, a.as_of)
    bad = report["overdue_actions"] or report["scheduled_overdue"]
    return report, 1 if bad else 0


_ACTIONS: dict[str, Action] = {
    "schedule": _schedule,
    "list": lambda s, c, a: ok({"audits": internal_audit.list_audits(s, a.area, a.status)}),
    "show": lambda s, c, a: ok(internal_audit.get_audit(s, a.code)),
    "start": lambda s, c, a: ok(internal_audit.start_audit(s, c.actor, a.code)),
    "finding": _finding,
    "complete": lambda s, c, a: ok(
        internal_audit.complete_audit(s, c.actor, a.code, a.completed_on)
    ),
    "verify": lambda s, c, a: ok(
        internal_audit.verify_finding(s, c.actor, a.code, a.verified_by, a.verified_on)
    ),
    "report": _report,
    "next": lambda s, c, a: ok(internal_audit.next_audits(s, a.as_of)),
}
