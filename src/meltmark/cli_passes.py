"""Site-pass commands: issue, sign in and out at the gate, and
the on-site and overstay report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import passes, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_COMMANDS: tuple[Command, ...] = (
    (
        "issue",
        "issue a site pass with an expiry date",
        ("--code", _REQ),
        ("--kind", {"required": True, "choices": specs.PASS_KINDS}),
        ("--person", _REQ),
        ("--expires-on", _REQ),
        ("--company", _EMPTY),
        ("--host", _EMPTY),
        ("--induction-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list passes with expiry state",
        ("--status", {"choices": specs.PASS_STATUSES}),
        ("--as-of", _EMPTY),
    ),
    ("show", "show one pass with its gate events", "code"),
    (
        "status",
        "move a pass to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.PASS_STATUSES}),
    ),
    (
        "sign-in",
        "sign a pass holder in; expired or uninducted refused",
        ("--code", _REQ),
        ("--pass-code", _REQ),
        ("--event-on", _EMPTY),
    ),
    (
        "sign-out",
        "sign a pass holder out at the gate",
        ("--code", _REQ),
        ("--pass-code", _REQ),
        ("--event-on", _EMPTY),
    ),
    ("report", "who is on site, overstays and uninducted contractors", ("--as-of", _EMPTY)),
)


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = passes.report(s, as_of=a.as_of or None)
    bad = report["overstays"] or report["uninducted_contractors"]
    return report, 1 if bad else 0


_ACTIONS: Actions = {
    "issue": lambda s, c, a: ok(
        passes.issue_pass(
            s,
            c.actor,
            a.code,
            a.kind,
            a.person,
            a.expires_on,
            company=a.company,
            host_code=a.host,
            induction_on=a.induction_on or None,
            notes=a.notes,
        )
    ),
    "list": lambda s, c, a: ok({"passes": passes.list_passes(s, a.status, as_of=a.as_of or None)}),
    "show": lambda s, c, a: ok(passes.get_pass(s, a.code)),
    "status": lambda s, c, a: ok(passes.set_pass_status(s, c.actor, a.code, a.status)),
    "sign-in": lambda s, c, a: ok(
        passes.sign_in(s, c.actor, a.code, a.pass_code, event_on=a.event_on or None)
    ),
    "sign-out": lambda s, c, a: ok(
        passes.sign_out(s, c.actor, a.code, a.pass_code, event_on=a.event_on or None)
    ),
    "report": _report,
}


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the site-pass command group."""
    return group_register(
        "passes", "visitor and contractor passes", "passes_command", _COMMANDS, _ACTIONS
    )(sub)
