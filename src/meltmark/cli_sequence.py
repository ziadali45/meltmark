"""Heat-sequence commands: plans, steps, changeover rules,
optimise, release and the furnace report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import sequence, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_SEQUENCE_COMMANDS: tuple[Command, ...] = (
    (
        "plan-create",
        "open a heat sequence plan",
        ("--code", _REQ),
        ("--furnace", _REQ),
        ("--planned-on", _EMPTY),
        ("--start-minute", {"type": int, "default": 360}),
        ("--notes", _EMPTY),
    ),
    (
        "plan-list",
        "list sequence plans",
        ("--furnace", _EMPTY),
        ("--status", {"choices": specs.SEQUENCE_STATUSES}),
    ),
    ("plan-show", "show a plan with timed steps", "code"),
    (
        "step-add",
        "append a heat to a plan",
        ("--code", _REQ),
        ("--plan", _REQ),
        ("--heat", _REQ),
        ("--family", {"required": True, "choices": specs.ALLOY_FAMILIES}),
        ("--charge-kg", {"required": True, "type": int}),
        ("--melt-minutes", {"required": True, "type": int}),
        ("--due-minute", {"required": True, "type": int}),
    ),
    (
        "rule-set",
        "state a changeover rule between alloy families",
        ("--code", _REQ),
        ("--from-family", {"required": True, "choices": specs.ALLOY_FAMILIES}),
        ("--to-family", {"required": True, "choices": specs.ALLOY_FAMILIES}),
        ("--minutes", {"required": True, "type": int}),
        ("--flush-kg", {"type": int, "default": 0}),
    ),
    ("optimise", "reorder a plan to its lowest score", "code"),
    ("release", "release an optimised plan; exit 1 if late", "code"),
    ("report", "sequence report by furnace"),
)


def _plan_create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        sequence.create_plan(
            s, c.actor, a.code, a.furnace, a.planned_on or None, a.start_minute, a.notes
        )
    )


def _step_add(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        sequence.add_step(
            s, c.actor, a.code, a.plan, a.heat, a.family, a.charge_kg, a.melt_minutes, a.due_minute
        )
    )


def _rule_set(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        sequence.set_changeover_rule(
            s, c.actor, a.code, a.from_family, a.to_family, a.minutes, a.flush_kg
        )
    )


_SEQUENCE_ACTIONS: Actions = {
    "plan-create": _plan_create,
    "plan-list": lambda s, c, a: ok({"plans": sequence.list_plans(s, a.furnace or None, a.status)}),
    "plan-show": lambda s, c, a: ok(sequence.get_plan(s, a.code)),
    "step-add": _step_add,
    "rule-set": _rule_set,
    "optimise": lambda s, c, a: ok(sequence.optimise_plan(s, c.actor, a.code)),
    "release": lambda s, c, a: ok(sequence.release_plan(s, c.actor, a.code)),
    "report": lambda s, c, a: ok(sequence.sequence_report(s)),
}

register = group_register(
    "sequence", "heat sequencing", "sequence_command", _SEQUENCE_COMMANDS, _SEQUENCE_ACTIONS
)
