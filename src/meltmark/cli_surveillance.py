"""Health-surveillance commands: programmes, enrolments, tests,
referrals and the overdue report. Employee codes only."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, surveillance
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_COMMANDS: tuple[Command, ...] = (
    (
        "programme-create",
        "start a surveillance programme on a test interval",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--kind", {"required": True, "choices": specs.SURVEILLANCE_KINDS}),
        ("--interval-days", {"type": int, "default": 365}),
        ("--notes", _EMPTY),
    ),
    (
        "programme-list",
        "list surveillance programmes with enrolment counts",
        ("--kind", {"choices": specs.SURVEILLANCE_KINDS}),
        ("--status", {"choices": specs.SURVEILLANCE_STATUSES}),
    ),
    ("programme-show", "show one programme with its enrolments", "code"),
    (
        "programme-status",
        "move a programme to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.SURVEILLANCE_STATUSES}),
    ),
    (
        "enrol",
        "enrol one employee code on a programme",
        ("--code", _REQ),
        ("--programme", _REQ),
        ("--employee", _REQ),
        ("--enrolled-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "test-record",
        "record a test result; exit 1 on refer",
        ("--code", _REQ),
        ("--enrolment", _REQ),
        ("--result", {"required": True, "choices": specs.SURVEILLANCE_RESULTS}),
        ("--tested-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "referral-close",
        "book or close one referral",
        "code",
        ("--status", {"choices": ("booked", "closed"), "default": "closed"}),
        ("--closed-on", _EMPTY),
    ),
    ("report", "overdue tests and open referrals", ("--as-of", _EMPTY)),
)


def _test_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    programme = surveillance.record_test(
        s,
        c.actor,
        a.code,
        a.enrolment,
        a.result,
        tested_on=a.tested_on or None,
        notes=a.notes,
    )
    return programme, 1 if a.result == "refer" else 0


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = surveillance.report(s, a.as_of or None)
    bad = report["overdue_tests"] or report["overdue_referrals"]
    return report, 1 if bad else 0


_ACTIONS: Actions = {
    "programme-create": lambda s, c, a: ok(
        surveillance.create_programme(
            s,
            c.actor,
            a.code,
            a.name,
            a.kind,
            interval_days=a.interval_days,
            notes=a.notes,
        )
    ),
    "programme-list": lambda s, c, a: ok(
        {"programmes": surveillance.list_programmes(s, a.kind, a.status)}
    ),
    "programme-show": lambda s, c, a: ok(surveillance.get_programme(s, a.code)),
    "programme-status": lambda s, c, a: ok(
        surveillance.set_programme_status(s, c.actor, a.code, a.status)
    ),
    "enrol": lambda s, c, a: ok(
        surveillance.enrol(
            s,
            c.actor,
            a.code,
            a.programme,
            a.employee,
            enrolled_on=a.enrolled_on or None,
            notes=a.notes,
        )
    ),
    "test-record": _test_record,
    "referral-close": lambda s, c, a: ok(
        surveillance.close_referral(
            s, c.actor, a.code, status=a.status, closed_on=a.closed_on or None
        )
    ),
    "report": _report,
}


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register the health-surveillance command group."""
    return group_register(
        "surveillance",
        "health surveillance programmes",
        "surveillance_command",
        _COMMANDS,
        _ACTIONS,
    )(sub)
