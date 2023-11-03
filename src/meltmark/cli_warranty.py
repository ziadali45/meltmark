"""Warranty commands: claim registration, decisions and analysis.
Claim cost is entered in currency units, stored in cents."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, warranty
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Action, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_cents

_COMMANDS: tuple[Command, ...] = (
    (
        "register",
        "register a warranty claim",
        ("--code", _REQ),
        ("--customer", _REQ),
        ("--part", _REQ),
        ("--failure-mode", {"required": True, "choices": specs.FAILURE_MODES}),
        ("--quantity", {"type": int, "required": True}),
        "--reported-on",
        ("--heat", _EMPTY),
    ),  # fmt: skip
    (
        "decide",
        "move a claim through investigation",
        "code",
        ("status", {"choices": specs.WARRANTY_STATUSES}),
        ("--confirmed", {"type": int, "default": 0}),
        ("--cost", {"default": "0"}),
        ("--resolution", _EMPTY),
        "--closed-on",
    ),  # fmt: skip
    ("show", "show one warranty claim", "code"),
    (
        "list",
        "list warranty claims",
        ("--status", {"choices": specs.WARRANTY_STATUSES}),
        "--customer",
    ),  # fmt: skip
    ("pareto", "failure-mode pareto of accepted claims"),
    ("trend", "monthly claim trend", ("--months", {"type": int, "default": 12})),
    ("report", "warranty totals, pareto and stale claims", "--as-of"),
)


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = warranty.warranty_report(s, a.as_of)
    return report, 1 if report["stale_open"] else 0


_ACTIONS: dict[str, Action] = {
    "register": lambda s, c, a: ok(
        warranty.register_claim(
            s,
            c.actor,
            a.code,
            a.customer,
            a.part,
            a.failure_mode,
            a.quantity,
            a.reported_on,
            a.heat,
        )
    ),
    "decide": lambda s, c, a: ok(
        warranty.decide_claim(
            s,
            c.actor,
            a.code,
            a.status,
            a.confirmed,
            parse_cents(a.cost),
            a.resolution,
            a.closed_on,
        )
    ),
    "show": lambda s, c, a: ok(warranty.get_claim(s, a.code)),
    "list": lambda s, c, a: ok({"claims": warranty.list_claims(s, a.status, a.customer)}),
    "pareto": lambda s, c, a: ok({"pareto": warranty.failure_pareto(s)}),
    "trend": lambda s, c, a: ok({"trend": warranty.monthly_trend(s, a.months)}),
    "report": _report,
}

register = group_register(
    "warranty", "warranty claims and analysis", "warranty_command", _COMMANDS, _ACTIONS
)
