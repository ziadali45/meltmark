"""5S audit commands: open, score pillars, close, report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import five_s, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "open a 5S audit",
        ("--code", _REQ),
        ("--area", _REQ),
        ("--auditor", _REQ),
        ("--audited-on", _EMPTY),
        ("--target-bp", {"type": int, "default": 8_000}),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list 5S audits",
        ("--area", _EMPTY),
        ("--status", {"choices": specs.FIVE_S_STATUSES}),
    ),
    ("show", "show an audit with pillar scores", "code"),
    (
        "score",
        "score one pillar 0..5",
        ("--code", _REQ),
        ("--audit", _REQ),
        ("--pillar", {"required": True, "choices": specs.FIVE_S_PILLARS}),
        ("--score", {"type": int, "required": True}),
        ("--findings", _EMPTY),
    ),
    ("close", "close an audit on complete pillars", "code"),
    ("report", "5S audit report"),
)


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        five_s.create_audit(
            s,
            c.actor,
            a.code,
            a.area,
            a.auditor,
            audited_on=a.audited_on or None,
            target_bp=a.target_bp,
            notes=a.notes,
        )
    )


def _close(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = five_s.close_audit(s, c.actor, a.code)
    return result, 0 if result["meets_target"] else 1


_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok({"audits": five_s.list_audits(s, a.area or None, a.status)}),
    "show": lambda s, c, a: ok(five_s.get_audit(s, a.code)),
    "score": lambda s, c, a: ok(
        five_s.record_score(s, c.actor, a.code, a.audit, a.pillar, a.score, a.findings)
    ),
    "close": _close,
    "report": lambda s, c, a: ok(five_s.five_s_report(s)),
}

register = group_register("five-s", "5S workplace audits", "five_s_command", _COMMANDS, _ACTIONS)
