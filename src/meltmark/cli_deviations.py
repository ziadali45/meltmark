"""Deviation request commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import deviations, deviations_report
from meltmark.cli_common import REQUIRED, SubParsers, add_command, group_builder, ok
from meltmark.config import Config
from meltmark.store import Store


def _build(grp: SubParsers) -> None:
    add_command(grp, "add", "request a deviation",
                ("--code", REQUIRED), ("--customer", REQUIRED),
                ("--part", REQUIRED), ("--description", REQUIRED),
                ("--quantity-limit", {"required": True, "type": int}),
                ("--reason", {"default": ""}), "--requested-on")  # fmt: skip
    add_command(grp, "show", "show one deviation", "code")
    add_command(
        grp,
        "decide",
        "approve or reject a deviation",
        "code",
        ("decision", {"choices": ("approved", "rejected")}),
        ("--by", REQUIRED),
        "--expires-on",
        "--decided-on",
    )
    add_command(
        grp,
        "use",
        "consume approved deviation quantity",
        "code",
        ("--quantity", {"required": True, "type": int}),
        "--on",
    )
    add_command(grp, "report", "ageing, expiring and expired deviations", "--as-of")


def _report(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    result = deviations_report.deviation_report(store, args.as_of)
    flagged = bool(result["expired_still_approved"] or result["ageing_requests"])
    return result, 1 if flagged else 0


register = group_builder(
    "deviation",
    "deviation requests",
    "deviation_command",
    _build,
    {
        "add": lambda s, c, a: ok(
            deviations.create_deviation(
                s,
                c.actor,
                a.code,
                a.customer,
                a.part,
                a.description,
                a.quantity_limit,
                reason=a.reason,
                requested_on=a.requested_on,
            )
        ),
        "show": lambda s, c, a: ok(deviations.get_deviation(s, a.code)),
        "decide": lambda s, c, a: ok(
            deviations.decide_deviation(
                s,
                c.actor,
                a.code,
                a.decision,
                a.by,
                expires_on=a.expires_on,
                decided_on=a.decided_on,
            )
        ),
        "use": lambda s, c, a: ok(deviations.use_deviation(s, c.actor, a.code, a.quantity, a.on)),
        "report": _report,
    },
)
