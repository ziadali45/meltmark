"""Sampling switching commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import switching
from meltmark.cli_common import SubParsers, add_command, group_builder, ok
from meltmark.config import Config
from meltmark.store import Store


def _build(grp: SubParsers) -> None:
    add_command(grp, "state", "severity state for one plan", "plan_code")
    add_command(grp, "record", "record a lot outcome, apply switching rules",
                "code", "plan_code",
                ("outcome", {"choices": ("accepted", "rejected")}),
                "--recorded-on")  # fmt: skip
    add_command(grp, "report", "severity across active plans")


def _report(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    result = switching.switching_report(store)
    return result, 1 if result["tightened_plans"] else 0


register = group_builder(
    "switching",
    "sampling severity switching",
    "switching_command",
    _build,
    {
        "state": lambda s, c, a: ok(switching.switching_state(s, a.plan_code)),
        "record": lambda s, c, a: ok(
            switching.record_outcome(s, c.actor, a.code, a.plan_code, a.outcome, a.recorded_on)
        ),
        "report": _report,
    },
)
