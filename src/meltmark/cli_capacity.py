"""Capacity-simulation commands: resource calendars, part routings,
scenarios and bottleneck evaluation. Efficiency and demand scale are
percent on the command line."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import capacity, specs
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Action, Handler, add_command, dispatcher, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp

_GROUP = "capacity"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    grp = group_subparsers(sub, _GROUP, "capacity simulation", "capacity_command")
    add_command(grp, "resource-set", "set a resource calendar", ("--code", _REQ),
                ("--kind", {"required": True, "choices": specs.RESOURCE_KINDS}),
                ("--hours-per-day", {"type": int, "required": True}),
                ("--days-per-week", {"type": int, "required": True}),
                "--asset", ("--efficiency-pct", {"default": "100"}))  # fmt: skip
    add_command(grp, "resource-list", "list resource calendars",
                ("--kind", {"choices": specs.RESOURCE_KINDS}))  # fmt: skip
    add_command(grp, "routing-set", "set routing minutes for a part", ("--code", _REQ),
                ("--part", _REQ),
                ("--kind", {"required": True, "choices": specs.RESOURCE_KINDS}),
                ("--minutes", {"type": int, "required": True}),
                ("--setup-minutes", {"type": int, "default": 0}))  # fmt: skip
    add_command(grp, "routing-show", "show a part routing", "part")
    add_command(grp, "scenario-create", "create a capacity scenario", ("--code", _REQ),
                ("--name", _REQ), ("--horizon-days", {"type": int, "required": True}))  # fmt: skip
    add_command(grp, "demand-add", "add demand to a scenario", ("--code", _REQ),
                ("--scenario", _REQ), ("--part", _REQ),
                ("--quantity", {"type": int, "required": True}), "--due")  # fmt: skip
    add_command(grp, "scenario-list", "list capacity scenarios",
                ("--status", {"choices": specs.SCENARIO_STATUSES}))  # fmt: skip
    add_command(grp, "scenario-show", "show a scenario with evaluation", "code")
    add_command(grp, "scenario-evaluate", "evaluate required vs available", "code", "--as-of")
    add_command(grp, "scenario-clone", "clone a scenario with scaled demand", "code",
                ("--new-code", _REQ), ("--scale-pct", {"default": "100"}))  # fmt: skip
    add_command(grp, "scenario-archive", "archive a scenario", "code")
    return {_GROUP: dispatcher(_ACTIONS, "capacity_command")}


def _evaluate(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = capacity.evaluate_scenario(s, c.actor, a.code, a.as_of)
    return result, 0 if result["feasible"] else 1


_ACTIONS: dict[str, Action] = {
    "resource-set": lambda s, c, a: ok(
        capacity.set_resource(
            s,
            c.actor,
            a.code,
            a.kind,
            a.hours_per_day,
            a.days_per_week,
            asset_code=a.asset or "",
            efficiency_bp=parse_bp(a.efficiency_pct),
        )
    ),
    "resource-list": lambda s, c, a: ok({"resources": capacity.list_resources(s, a.kind)}),
    "routing-set": lambda s, c, a: ok(
        capacity.set_routing(s, c.actor, a.code, a.part, a.kind, a.minutes, a.setup_minutes)
    ),
    "routing-show": lambda s, c, a: ok(capacity.get_routing(s, a.part)),
    "scenario-create": lambda s, c, a: ok(
        capacity.create_scenario(s, c.actor, a.code, a.name, a.horizon_days)
    ),
    "demand-add": lambda s, c, a: ok(
        capacity.add_demand(s, c.actor, a.code, a.scenario, a.part, a.quantity, a.due)
    ),
    "scenario-list": lambda s, c, a: ok({"scenarios": capacity.list_scenarios(s, a.status)}),
    "scenario-show": lambda s, c, a: ok(capacity.get_scenario(s, a.code)),
    "scenario-evaluate": _evaluate,
    "scenario-clone": lambda s, c, a: ok(
        capacity.clone_scenario(s, c.actor, a.code, a.new_code, parse_bp(a.scale_pct))
    ),
    "scenario-archive": lambda s, c, a: ok(capacity.archive_scenario(s, c.actor, a.code)),
}
