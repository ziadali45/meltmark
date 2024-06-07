"""Weld repair commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import weld_repairs
from meltmark.cli_common import REQUIRED, SubParsers, add_command, group_builder, ok
from meltmark.config import Config
from meltmark.store import Store


def _build(grp: SubParsers) -> None:
    add_command(grp, "plan", "plan a weld repair",
                ("--code", REQUIRED), ("--lot", REQUIRED),
                ("--defect", REQUIRED), ("--procedure", REQUIRED),
                ("--customer-approved", {"action": "store_true"}),
                "--planned-on")  # fmt: skip
    add_command(grp, "show", "show one repair", "code")
    add_command(
        grp,
        "weld",
        "record welding by a named welder",
        "code",
        ("--welder", REQUIRED),
        "--welded-on",
    )
    add_command(
        grp,
        "inspect",
        "post-weld inspection result",
        "code",
        ("--method", REQUIRED),
        ("--result", {"required": True, "choices": ("pass", "fail")}),
    )
    add_command(grp, "report", "repairs by status and acceptance rate")


def _report(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    result = weld_repairs.repair_report(store)
    return result, 1 if result["awaiting_inspection"] else 0


register = group_builder(
    "weld",
    "weld repair of castings",
    "weld_command",
    _build,
    {
        "plan": lambda s, c, a: ok(
            weld_repairs.plan_repair(
                s,
                c.actor,
                a.code,
                a.lot,
                a.defect,
                a.procedure,
                customer_approved=a.customer_approved,
                planned_on=a.planned_on,
            )
        ),
        "show": lambda s, c, a: ok(weld_repairs.get_repair(s, a.code)),
        "weld": lambda s, c, a: ok(
            weld_repairs.record_weld(s, c.actor, a.code, a.welder, a.welded_on)
        ),
        "inspect": lambda s, c, a: ok(
            weld_repairs.inspect_repair(s, c.actor, a.code, a.method, a.result)
        ),
        "report": _report,
    },
)
