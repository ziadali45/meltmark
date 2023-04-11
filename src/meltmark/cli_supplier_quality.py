"""Supplier quality commands: audits, approved list, corrective
actions, scorecards and the quality report. Scores are percent on
the command line, basis points in storage."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, supplier_quality
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Action, Handler, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    sq = group_subparsers(sub, "supplier-quality", "supplier quality", "supplier_quality_command")
    add_command(sq, "audit-add", "record a supplier audit", ("--code", _REQ),
                ("--supplier", _REQ), ("--score", _REQ),
                ("--result", {"required": True, "choices": specs.AUDIT_RESULTS}),
                "--audited-on", ("--auditor", _EMPTY), ("--findings", _EMPTY),
                "--next-due-on")  # fmt: skip
    add_command(sq, "audit-list", "list supplier audits", "--supplier",
                ("--result", {"choices": specs.AUDIT_RESULTS}))  # fmt: skip
    add_command(sq, "approve", "add a supplier to the approved list", ("--code", _REQ),
                ("--supplier", _REQ),
                ("--scope", {"default": "all", "choices": specs.APPROVAL_SCOPES}),
                ("--status", {"default": "approved", "choices": specs.APPROVAL_STATUSES}),
                "--approved-on", "--expires-on", ("--approved-by", _EMPTY),
                ("--reason", _EMPTY))  # fmt: skip
    add_command(sq, "approval-set-status", "change an approval standing", "code",
                ("status", {"choices": specs.APPROVAL_STATUSES}),
                ("--reason", _EMPTY))  # fmt: skip
    add_command(sq, "approved-list", "the approved supplier list", "--as-of")
    add_command(sq, "corrective-open", "open an 8D corrective action", ("--code", _REQ),
                ("--supplier", _REQ), ("--title", _REQ), ("--issue", _REQ),
                ("--owner", _EMPTY), "--due-on", "--opened-on")  # fmt: skip
    add_command(sq, "corrective-advance", "advance a corrective action", "code",
                ("status", {"choices": specs.CORRECTIVE_STATUSES}),
                ("--note", _EMPTY), "--on")  # fmt: skip
    add_command(sq, "corrective-list", "list corrective actions", "--supplier",
                ("--status", {"choices": specs.CORRECTIVE_STATUSES}))  # fmt: skip
    add_command(sq, "corrective-show", "show one corrective action", "code")
    add_command(sq, "scorecard", "delivery quality price scorecard", "supplier", "--as-of")
    add_command(sq, "report", "supplier quality report", "--as-of")
    return {"supplier-quality": _dispatch}


def _dispatch(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.supplier_quality_command](store, config, args)


_ACTIONS: dict[str, Action] = {
    "audit-add": lambda s, c, a: ok(
        supplier_quality.record_audit(
            s,
            c.actor,
            a.code,
            a.supplier,
            parse_bp(a.score),
            a.result,
            audited_on=a.audited_on,
            auditor=a.auditor,
            findings=a.findings,
            next_due_on=a.next_due_on,
        )
    ),
    "audit-list": lambda s, c, a: ok(
        {"audits": supplier_quality.list_audits(s, a.supplier, a.result)}
    ),
    "approve": lambda s, c, a: ok(
        supplier_quality.approve_supplier(
            s,
            c.actor,
            a.code,
            a.supplier,
            scope=a.scope,
            status=a.status,
            approved_on=a.approved_on,
            expires_on=a.expires_on,
            approved_by=a.approved_by,
            reason=a.reason,
        )
    ),
    "approval-set-status": lambda s, c, a: ok(
        supplier_quality.set_approval_status(s, c.actor, a.code, a.status, a.reason)
    ),
    "approved-list": lambda s, c, a: ok(
        {"approved": supplier_quality.approved_suppliers(s, a.as_of)}
    ),
    "corrective-open": lambda s, c, a: ok(
        supplier_quality.open_corrective_action(
            s,
            c.actor,
            a.code,
            a.supplier,
            a.title,
            a.issue,
            owner=a.owner,
            due_on=a.due_on,
            opened_on=a.opened_on,
        )
    ),
    "corrective-advance": lambda s, c, a: ok(
        supplier_quality.advance_corrective_action(s, c.actor, a.code, a.status, a.note, a.on)
    ),
    "corrective-list": lambda s, c, a: ok(
        {"corrective_actions": supplier_quality.list_corrective_actions(s, a.supplier, a.status)}
    ),
    "corrective-show": lambda s, c, a: ok(supplier_quality.get_corrective_action(s, a.code)),
    "scorecard": lambda s, c, a: ok(supplier_quality.supplier_scorecard(s, a.supplier, a.as_of)),
    "report": lambda s, c, a: ok(supplier_quality.supplier_quality_report(s, a.as_of)),
}
