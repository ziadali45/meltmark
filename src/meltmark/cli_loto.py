"""Lockout/tagout commands: draft procedures, their energy
sources, activation, periodic audits, and the review report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import loto, specs
from meltmark.cli_common import EMPTY_DEFAULT, REQUIRED, Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_LOTO_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "open a draft lockout procedure",
        ("--code", REQUIRED),
        ("--equipment", REQUIRED),
        ("--area", EMPTY_DEFAULT),
        ("--revision", {"type": int, "default": 1}),
        ("--notes", EMPTY_DEFAULT),
    ),
    (
        "list",
        "list lockout procedures",
        ("--area", EMPTY_DEFAULT),
        ("--status", {"choices": specs.LOTO_STATUSES}),
    ),
    ("show", "show a procedure with energy sources and audits", "code"),
    (
        "source",
        "add an energy source to a draft procedure",
        ("--code", REQUIRED),
        ("--procedure", REQUIRED),
        ("--energy-kind", {"required": True, "choices": specs.LOTO_ENERGY_KINDS}),
        ("--isolation-point", REQUIRED),
        ("--lock-device", EMPTY_DEFAULT),
        ("--verification", EMPTY_DEFAULT),
    ),
    (
        "complete-source",
        "fill in a source lock device and verification",
        "code",
        ("--lock-device", REQUIRED),
        ("--verification", REQUIRED),
    ),
    ("activate", "activate a complete draft procedure", "code"),
    (
        "audit",
        "record a periodic audit; exit 1 on fail",
        ("--code", REQUIRED),
        ("--procedure", REQUIRED),
        ("--auditor", REQUIRED),
        ("--result", {"required": True, "choices": specs.LOTO_AUDIT_RESULTS}),
        ("--audited-on", EMPTY_DEFAULT),
        ("--findings", {"type": int, "default": 0}),
    ),
    ("retire", "retire a procedure", "code"),
    ("report", "lockout report with overdue reviews", ("--as-of", EMPTY_DEFAULT)),
)


def _audit(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = loto.record_audit(
        s,
        c.actor,
        a.code,
        a.procedure,
        a.auditor,
        a.result,
        audited_on=a.audited_on or None,
        findings=a.findings,
    )
    return result, 0 if a.result == "pass" else 1


_LOTO_ACTIONS: Actions = {
    "create": lambda s, c, a: ok(
        loto.create_procedure(
            s, c.actor, a.code, a.equipment, area=a.area, revision=a.revision, notes=a.notes
        )
    ),
    "list": lambda s, c, a: ok({"procedures": loto.list_procedures(s, a.area or None, a.status)}),
    "show": lambda s, c, a: ok(loto.get_procedure(s, a.code)),
    "source": lambda s, c, a: ok(
        loto.add_energy_source(
            s,
            c.actor,
            a.code,
            a.procedure,
            a.energy_kind,
            a.isolation_point,
            lock_device=a.lock_device,
            verification=a.verification,
        )
    ),
    "complete-source": lambda s, c, a: ok(
        loto.complete_energy_source(s, c.actor, a.code, a.lock_device, a.verification)
    ),
    "activate": lambda s, c, a: ok(loto.activate_procedure(s, c.actor, a.code)),
    "audit": _audit,
    "retire": lambda s, c, a: ok(loto.retire_procedure(s, c.actor, a.code)),
    "report": lambda s, c, a: ok(loto.loto_report(s, a.as_of or None)),
}

register = group_register(
    "loto", "lockout/tagout procedures", "loto_command", _LOTO_COMMANDS, _LOTO_ACTIONS
)
