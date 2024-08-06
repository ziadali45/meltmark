"""Quality agreement commands: draft, clauses, activation, reviews,
coverage check and the expiry/breach report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import agreements, agreements_report, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_COMMANDS: tuple[Command, ...] = (
    (
        "add",
        "draft a customer quality agreement",
        ("--code", _REQ),
        ("--customer", _REQ),
        ("--title", _REQ),
        ("--effective-from", _REQ),
        ("--effective-to", _EMPTY),
        ("--part", _EMPTY),
        ("--review-due-on", _EMPTY),
        ("--owner", _EMPTY),
    ),
    ("show", "show one agreement with clauses and reviews", "code"),
    (
        "list",
        "list agreements with clause and review counts",
        ("--customer", _EMPTY),
        ("--status", {"choices": specs.AGREEMENT_STATUSES}),
    ),
    (
        "clause-add",
        "add a clause to a draft agreement",
        "code",
        ("--clause-code", _REQ),
        ("--kind", {"required": True, "choices": specs.CLAUSE_KINDS}),
        ("--limit", {"type": int}),
        ("--description", _EMPTY),
    ),
    (
        "transition",
        "activate, expire or supersede an agreement",
        "code",
        ("status", {"choices": specs.AGREEMENT_STATUSES}),
    ),
    (
        "review",
        "record a periodic review judged against the ppm clause",
        "code",
        ("--review-code", _REQ),
        ("--reviewed-on", _REQ),
        ("--reviewer", _REQ),
        ("--outcome", {"required": True, "choices": specs.REVIEW_OUTCOMES}),
        ("--measured-ppm", {"type": int}),
        ("--notes", _EMPTY),
    ),
    (
        "coverage",
        "whether an active agreement covers a customer and part",
        ("--customer", _REQ),
        ("--part", _EMPTY),
        ("--on", _EMPTY),
    ),
    (
        "report",
        "expiring agreements, reviews due, breaches, uncovered customers",
        ("--as-of", _EMPTY),
        ("--within-days", {"type": int, "default": 90}),
    ),
)


def _coverage(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = agreements.coverage(s, a.customer, a.part, a.on or None)
    return result, 0 if result["covered"] else 1


def _agreement_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = agreements_report.agreement_report(s, a.as_of or None, a.within_days)
    flagged = bool(result["breaches"] or result["uncovered_customers"])
    return result, 1 if flagged else 0


_ACTIONS: Actions = {
    "add": lambda s, c, a: ok(
        agreements.create_agreement(
            s,
            c.actor,
            a.code,
            a.customer,
            a.title,
            a.effective_from,
            effective_to=a.effective_to or None,
            part_number=a.part,
            review_due_on=a.review_due_on or None,
            owner=a.owner,
        )
    ),
    "show": lambda s, c, a: ok(agreements.get_agreement(s, a.code)),
    "list": lambda s, c, a: ok(
        {"agreements": agreements.list_agreements(s, a.customer or None, a.status)}
    ),
    "clause-add": lambda s, c, a: ok(
        agreements.add_clause(
            s, c.actor, a.clause_code, a.code, a.kind, a.limit, description=a.description
        )
    ),
    "transition": lambda s, c, a: ok(agreements.transition(s, c.actor, a.code, a.status)),
    "review": lambda s, c, a: ok(
        agreements.record_review(
            s,
            c.actor,
            a.review_code,
            a.code,
            a.reviewed_on,
            a.reviewer,
            a.outcome,
            measured_ppm=a.measured_ppm,
            notes=a.notes,
        )
    ),
    "coverage": _coverage,
    "report": _agreement_report,
}

register = group_register(
    "agreement", "customer quality agreements", "agreement_command", _COMMANDS, _ACTIONS
)
