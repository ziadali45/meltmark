"""Waste and utilities commands: consignments, metered periods,
targets and the environmental report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import environment, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Action, Handler, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_grams, parse_milli

_GROUP = "environment"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    env = group_subparsers(sub, _GROUP, "waste and utilities", "environment_command")
    add_command(env, "waste-add", "record a waste consignment", ("--code", _REQ),
                ("--stream", {"required": True, "choices": specs.WASTE_STREAMS}),
                ("--quantity-kg", _REQ),
                ("--disposal-method", {"required": True, "choices": specs.DISPOSAL_METHODS}),
                ("--disposal-cost-cents", {"type": int, "default": 0}),
                ("--contractor", _EMPTY), ("--manifest-ref", _EMPTY), "--recorded-on")  # fmt: skip
    add_command(env, "waste-list", "list waste consignments",
                ("--stream", {"choices": specs.WASTE_STREAMS}), "--since", "--until")  # fmt: skip
    add_command(env, "utility-add", "record utility usage for a period", ("--code", _REQ),
                ("--utility", {"required": True, "choices": specs.UTILITIES}),
                ("--quantity", _REQ), ("--unit", _REQ),
                ("--period-start", _REQ), ("--period-end", _REQ),
                ("--cost-cents", {"type": int, "default": 0}),
                ("--meter", _EMPTY))  # fmt: skip
    add_command(env, "utility-list", "list utility readings",
                ("--utility", {"choices": specs.UTILITIES}), "--since")  # fmt: skip
    add_command(env, "target-set", "state an environmental target", ("--code", _REQ),
                ("--metric", _REQ), ("--limit", _REQ), ("--unit", _EMPTY),
                ("--period", {"default": "monthly"}))  # fmt: skip
    add_command(env, "report", "environmental report for a period",
                ("--since", _REQ), ("--until", _REQ))  # fmt: skip
    return {_GROUP: _dispatch}


def _dispatch(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.environment_command](store, config, args)


_ACTIONS: dict[str, Action] = {
    "waste-add": lambda s, c, a: ok(
        environment.record_waste(
            s,
            c.actor,
            a.code,
            a.stream,
            parse_grams(a.quantity_kg),
            a.disposal_method,
            disposal_cost_cents=a.disposal_cost_cents,
            contractor=a.contractor,
            manifest_ref=a.manifest_ref,
            recorded_on=a.recorded_on,
        )
    ),
    "waste-list": lambda s, c, a: ok(
        {"waste": environment.list_waste(s, a.stream, a.since, a.until)}
    ),
    "utility-add": lambda s, c, a: ok(
        environment.record_utility(
            s,
            c.actor,
            a.code,
            a.utility,
            parse_milli(a.quantity, "utility quantity"),
            a.unit,
            a.period_start,
            a.period_end,
            cost_cents=a.cost_cents,
            meter=a.meter,
        )
    ),
    "utility-list": lambda s, c, a: ok(
        {"utilities": environment.list_utilities(s, a.utility, a.since)}
    ),
    "target-set": lambda s, c, a: ok(
        environment.set_target(
            s,
            c.actor,
            a.code,
            a.metric,
            parse_milli(a.limit, "target limit"),
            unit=a.unit,
            period=a.period,
        )
    ),
    "report": lambda s, c, a: _report(s, a),
}


def _report(store: Store, args: argparse.Namespace) -> tuple[Any, int]:
    report = environment.environmental_report(store, args.since, args.until)
    return report, 1 if report["targets_breached"] else 0
