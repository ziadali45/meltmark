"""Process-validation commands: protocols, criteria, measured runs,
approval with expiry, and the revalidation report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, validation, validation_approval
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok
from meltmark.cli_common import parse_int_assignments as parse_int_assignments

_VALIDATION_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "create a validation protocol",
        ("--code", _REQ),
        ("--process", _REQ),
        ("--kind", {"required": True, "choices": specs.VALIDATION_KINDS}),
        ("--part", _EMPTY),
        ("--asset", _EMPTY),
        ("--supersedes", _EMPTY),
    ),
    (
        "criterion-add",
        "declare an acceptance criterion",
        ("--code", _REQ),
        ("--protocol", _REQ),
        ("--name", _REQ),
        ("--kind", {"required": True, "choices": specs.CRITERION_KINDS}),
        ("--limit-low", {"type": int}),
        ("--limit-high", {"type": int}),
        ("--unit", _EMPTY),
    ),
    ("show", "show a protocol with criteria and runs", "code"),
    (
        "list",
        "list validation protocols",
        "--process",
        ("--status", {"choices": specs.VALIDATION_STATUSES}),
    ),
    (
        "run",
        "record a measured run",
        ("--code", _REQ),
        ("--protocol", _REQ),
        ("--measure", {"action": "append", "default": [], "metavar": "NAME=VALUE"}),
        "--run-on",
        ("--operator", _EMPTY),
        ("--note", _EMPTY),
    ),
    (
        "approve",
        "approve after a passing run",
        "code",
        ("--approver", _REQ),
        ("--expires-on", _REQ),
        "--approved-on",
    ),
    ("withdraw", "withdraw a protocol", "code", ("--reason", _REQ)),
    (
        "report",
        "validation expiry report",
        "--as-of",
        ("--warn-days", {"type": int, "default": 30}),
    ),
)


def _run(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    measurements = parse_int_assignments(a.measure, "measurement", "value")
    result = validation.record_run(
        s,
        c.actor,
        a.code,
        a.protocol,
        measurements,
        run_on=a.run_on,
        operator=a.operator,
        note=a.note,
    )
    return result, 0 if result["result"] == "pass" else 1


def _validation_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = validation_approval.validation_report(s, as_of=a.as_of, warn_days=a.warn_days)
    return result, 1 if result["expired"] else 0


_ACTIONS: Actions = {
    "create": lambda s, c, a: ok(
        validation.create_protocol(
            s,
            c.actor,
            a.code,
            a.process,
            a.kind,
            part_number=a.part,
            asset_code=a.asset,
            supersedes_code=a.supersedes,
        )
    ),
    "criterion-add": lambda s, c, a: ok(
        validation.add_criterion(
            s,
            c.actor,
            a.code,
            a.protocol,
            a.name,
            a.kind,
            limit_low=a.limit_low,
            limit_high=a.limit_high,
            unit=a.unit,
        )
    ),
    "show": lambda s, c, a: ok(validation.get_protocol(s, a.code)),
    "list": lambda s, c, a: ok({"protocols": validation.list_protocols(s, a.process, a.status)}),
    "run": _run,
    "approve": lambda s, c, a: ok(
        validation_approval.approve_protocol(
            s,
            c.actor,
            a.code,
            a.approver,
            a.expires_on,
            approved_on=a.approved_on,
        )
    ),
    "withdraw": lambda s, c, a: ok(
        validation_approval.withdraw_protocol(s, c.actor, a.code, a.reason)
    ),
    "report": _validation_report,
}

register = group_register(
    "validation",
    "process validation protocols",
    "validation_command",
    _VALIDATION_COMMANDS,
    _ACTIONS,
)
