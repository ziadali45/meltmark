"""Charge optimisation commands: plans, candidates, the solver,
release and the alloy report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import charge_plan, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_CHARGE_COMMANDS: tuple[Command, ...] = (
    (
        "plan-create",
        "open a charge optimisation plan",
        ("--code", _REQ),
        ("--alloy", _REQ),
        ("--element", _REQ),
        ("--total-kg", {"required": True, "type": int}),
        ("--min-bp", {"required": True, "type": int}),
        ("--max-bp", {"required": True, "type": int}),
        ("--notes", _EMPTY),
    ),
    (
        "candidate-add",
        "offer a candidate material to a plan",
        ("--code", _REQ),
        ("--plan", _REQ),
        ("--material", _REQ),
        ("--cost-cents-per-kg", {"required": True, "type": int}),
        ("--element-bp", {"required": True, "type": int}),
        ("--available-kg", {"required": True, "type": int}),
        ("--carbon-milli-kg-per-kg", {"type": int, "default": 0}),
    ),
    (
        "plan-list",
        "list charge plans",
        ("--alloy", _EMPTY),
        ("--status", {"choices": specs.CHARGE_PLAN_STATUSES}),
    ),
    ("plan-show", "show a plan with candidates and blend", "code"),
    ("optimise", "record the cheapest feasible blend", "code"),
    ("release", "release an optimised plan to the melt shop", "code"),
    ("cancel", "cancel a draft or optimised plan", "code"),
    ("report", "charge report by alloy"),
)


def _plan_create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        charge_plan.create_plan(
            s, c.actor, a.code, a.alloy, a.element, a.total_kg, a.min_bp, a.max_bp, a.notes
        )
    )


def _candidate_add(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        charge_plan.add_candidate(
            s,
            c.actor,
            a.code,
            a.plan,
            a.material,
            a.cost_cents_per_kg,
            a.element_bp,
            a.available_kg,
            a.carbon_milli_kg_per_kg,
        )
    )


_CHARGE_ACTIONS: Actions = {
    "plan-create": _plan_create,
    "candidate-add": _candidate_add,
    "plan-list": lambda s, c, a: ok(
        {"plans": charge_plan.list_plans(s, a.alloy or None, a.status)}
    ),
    "plan-show": lambda s, c, a: ok(charge_plan.get_plan(s, a.code)),
    "optimise": lambda s, c, a: ok(charge_plan.optimise_plan(s, c.actor, a.code)),
    "release": lambda s, c, a: ok(charge_plan.release_plan(s, c.actor, a.code)),
    "cancel": lambda s, c, a: ok(charge_plan.cancel_plan(s, c.actor, a.code)),
    "report": lambda s, c, a: ok(charge_plan.charge_report(s)),
}

register = group_register(
    "charge", "charge optimisation", "charge_command", _CHARGE_COMMANDS, _CHARGE_ACTIONS
)
