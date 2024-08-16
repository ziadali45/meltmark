"""PPAP submission commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cli_common as cc
from meltmark import ppap, specs, supplier_ppap
from meltmark.cli_common import Actions, Handler, add_command, dispatcher, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store

_R = cc.REQUIRED
_E = cc.EMPTY_DEFAULT
_GROUP = "ppap"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, _GROUP, "ppap submissions", "ppap_command")
    add_command(
        grp, "create", "open a ppap submission",
        ("--code", _R), ("--part", _R), ("--customer", _R),
        ("--level", {"type": int, "default": 3}),
        ("--revision", _E), ("--reason", _E),
    )  # fmt: skip
    add_command(
        grp, "list", "list ppap submissions", "--part", "--customer",
        ("--disposition", {"choices": specs.PPAP_STATUSES}),
    )  # fmt: skip
    add_command(grp, "show", "show a submission with elements", "code")
    add_command(
        grp, "element", "record one ppap element",
        ("--code", _R), ("--submission", _R),
        ("--element", {"required": True, "choices": specs.PPAP_ELEMENTS}),
        ("--status", {"choices": ppap.ELEMENT_STATUSES, "default": "present"}),
        ("--reference", _E), ("--notes", _E),
    )  # fmt: skip
    add_command(grp, "submit", "submit to the customer", "code", "--submitted-on")
    add_command(
        grp, "disposition", "record the customer disposition", "code",
        ("--verdict", {"required": True, "choices": ("approved", "interim", "rejected")}),
        ("--by", _R), "--on", "--interim-until", ("--notes", _E),
    )  # fmt: skip
    add_command(grp, "report", "ppap report", "--as-of")
    add_command(
        grp, "supplier-link", "require supplier PPAP evidence",
        ("--code", _R), ("--supplier", _R),
        ("--scope", {"required": True, "choices": specs.SUPPLIER_PPAP_SCOPES}),
        ("--submission", _E), ("--part", _E), ("--due-on", _E), ("--reference", _E),
    )  # fmt: skip
    add_command(
        grp, "supplier-links", "list supplier PPAP links",
        ("--supplier", _E),
        ("--status", {"choices": specs.SUPPLIER_PPAP_STATUSES}), ("--as-of", _E),
    )  # fmt: skip
    add_command(
        grp, "supplier-link-status", "move a supplier PPAP link", "code",
        ("status", {"choices": specs.SUPPLIER_PPAP_STATUSES}),
        ("--on", _E), ("--expires-on", _E),
    )  # fmt: skip
    add_command(
        grp, "supplier-report", "overdue, expiring and uncovered suppliers",
        ("--as-of", _E), ("--within-days", {"type": int, "default": 90}),
    )  # fmt: skip
    return {_GROUP: dispatcher(_ACTIONS, "ppap_command")}


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(ppap.create_submission(
        s, c.actor, a.code, a.part, a.customer, level=a.level,
        revision=a.revision, reason=a.reason,
    ))  # fmt: skip


def _element(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(ppap.record_element(
        s, c.actor, a.code, a.submission, a.element, status=a.status,
        reference=a.reference, notes=a.notes,
    ))  # fmt: skip


def _disposition(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = ppap.disposition(
        s, c.actor, a.code, a.verdict, a.by, disposition_on=a.on,
        interim_until=a.interim_until, notes=a.notes,
    )  # fmt: skip
    return result, 0 if result["disposition"] == "approved" else 1


def _ppap_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = ppap.ppap_report(s, a.as_of)
    return report, 1 if report["interim_expired"] else 0


def _supplier_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = supplier_ppap.supplier_ppap_report(s, a.as_of or None, a.within_days)
    flagged = bool(report["overdue"] or report["uncovered_suppliers"])
    return report, 1 if flagged else 0


_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok(
        {"submissions": ppap.list_submissions(s, a.part, a.customer, a.disposition)}
    ),
    "show": lambda s, c, a: ok(ppap.get_submission(s, a.code)),
    "element": _element,
    "submit": lambda s, c, a: ok(ppap.submit(s, c.actor, a.code, a.submitted_on)),
    "disposition": _disposition,
    "report": _ppap_report,
    "supplier-link": lambda s, c, a: ok(
        supplier_ppap.create_link(
            s,
            c.actor,
            a.code,
            a.supplier,
            a.scope,
            submission_code=a.submission or None,
            part_number=a.part,
            due_on=a.due_on or None,
            reference=a.reference,
        )
    ),
    "supplier-links": lambda s, c, a: ok(
        {"links": supplier_ppap.list_links(s, a.supplier or None, a.status, a.as_of or None)}
    ),
    "supplier-link-status": lambda s, c, a: ok(
        supplier_ppap.set_link_status(
            s, c.actor, a.code, a.status, on=a.on or None, expires_on=a.expires_on or None
        )
    ),
    "supplier-report": _supplier_report,
}
