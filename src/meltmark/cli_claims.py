"""Supplier cost-recovery claim commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import specs, supplier_claims, supplier_claims_report
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, SubParsers, add_command, group_builder, ok
from meltmark.config import Config
from meltmark.store import Store


def _build(grp: SubParsers) -> None:
    add_command(grp, "add", "draft a cost-recovery claim", ("--code", _REQ),
                ("--supplier", _REQ),
                ("--category", {"required": True, "choices": specs.CLAIM_CATEGORIES}),
                ("--description", _REQ),
                ("--claimed-cents", {"required": True, "type": int}),
                ("--opened-on", _EMPTY), ("--reference", _EMPTY))  # fmt: skip
    add_command(grp, "show", "show one claim", "code")
    add_command(grp, "list", "list claims", ("--supplier", _EMPTY),
                ("--status", {"choices": specs.CLAIM_STATUSES}))  # fmt: skip
    add_command(grp, "advance", "submit, accept, reject or settle", "code",
                ("status", {"choices": specs.CLAIM_STATUSES}),
                ("--recovered-cents", {"type": int}), ("--on", _EMPTY))  # fmt: skip
    add_command(grp, "report", "outstanding claims and recovery rate", "--as-of")


def _claims_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = supplier_claims_report.claim_report(s, a.as_of)
    return result, 1 if result["outstanding_cents"] else 0


_ACTIONS: Actions = {
    "add": lambda s, c, a: ok(
        supplier_claims.create_claim(
            s,
            c.actor,
            a.code,
            a.supplier,
            a.category,
            a.description,
            a.claimed_cents,
            opened_on=a.opened_on or None,
            reference=a.reference,
        )
    ),
    "show": lambda s, c, a: ok(supplier_claims.get_claim(s, a.code)),
    "list": lambda s, c, a: ok(
        {"claims": supplier_claims.list_claims(s, a.supplier or None, a.status)}
    ),
    "advance": lambda s, c, a: ok(
        supplier_claims.advance_claim(
            s,
            c.actor,
            a.code,
            a.status,
            recovered_cents=a.recovered_cents,
            on=a.on or None,
        )
    ),
    "report": _claims_report,
}

register = group_builder("claim", "supplier cost recovery", "claim_command", _build, _ACTIONS)
