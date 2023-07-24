"""Customer complaint commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cli_common, complaints, specs
from meltmark.cli_common import Action, Handler, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store

_R = cli_common.REQUIRED
_E = cli_common.EMPTY_DEFAULT
_GROUP = "complaint"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, _GROUP, "customer complaints", "complaint_command")
    add_command(
        grp, "raise", "raise a customer complaint",
        ("--code", _R), ("--customer", _R), ("--title", _R),
        ("--source", {"choices": specs.COMPLAINT_SOURCES, "default": "customer"}),
        ("--severity", {"choices": specs.COMPLAINT_SEVERITIES, "default": "major"}),
        ("--part", _E), ("--lot", _E), ("--description", _E),
        ("--quantity", {"type": int, "default": 0}),
        "--received-on", "--response-due-on", ("--owner", _E),
    )  # fmt: skip
    add_command(
        grp, "list", "list customer complaints", "--customer",
        ("--status", {"choices": specs.COMPLAINT_STATUSES}),
        ("--severity", {"choices": specs.COMPLAINT_SEVERITIES}),
    )  # fmt: skip
    add_command(grp, "show", "show one complaint", "code")
    add_command(
        grp, "advance", "advance one complaint step", "code",
        ("--step", {"required": True, "choices": specs.COMPLAINT_STATUSES[1:]}),
        ("--evidence", _R), "--closed-on",
    )  # fmt: skip
    add_command(grp, "report", "complaint report", "--as-of")
    return {_GROUP: _dispatch}


def _dispatch(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.complaint_command](store, config, args)


def _raise(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        complaints.raise_complaint(
            s,
            c.actor,
            a.code,
            a.customer,
            a.title,
            source=a.source,
            severity=a.severity,
            part_number=a.part,
            lot_code=a.lot,
            description=a.description,
            quantity=a.quantity,
            received_on=a.received_on,
            response_due_on=a.response_due_on,
            owner=a.owner,
        )
    )


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = complaints.complaint_report(s, a.as_of)
    bad = report["response_overdue"] or report["critical_open"]
    return report, 1 if bad else 0


_ACTIONS: dict[str, Action] = {
    "raise": _raise,
    "list": lambda s, c, a: ok(
        {"complaints": complaints.list_complaints(s, a.customer, a.status, a.severity)}
    ),
    "show": lambda s, c, a: ok(complaints.get_complaint(s, a.code)),
    "advance": lambda s, c, a: ok(
        complaints.advance_complaint(s, c.actor, a.code, a.step, a.evidence, closed_on=a.closed_on)
    ),
    "report": _report,
}
