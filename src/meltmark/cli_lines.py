"""Moulding line commands: lines, stations, takt balance."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import line_balance, specs
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_COMMANDS: tuple[Command, ...] = (
    (
        "add",
        "create a moulding line",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--shift-minutes", {"type": int, "default": 450}),
        ("--downtime-minutes", {"type": int, "default": 30}),
    ),
    ("show", "show one line with stations", "code"),
    ("list", "list lines with station counts", ("--status", {"choices": specs.LINE_STATUSES})),
    (
        "set-status",
        "activate, maintain or retire a line",
        "code",
        ("status", {"choices": specs.LINE_STATUSES}),
    ),
    (
        "station-add",
        "add a station to a line",
        "code",
        ("--station-code", _REQ),
        ("--sequence", {"required": True, "type": int}),
        ("--kind", {"required": True, "choices": specs.STATION_KINDS}),
        ("--cycle-seconds", {"required": True, "type": int}),
        ("--operators", {"type": int, "default": 1}),
        ("--parallel-units", {"type": int, "default": 1}),
    ),
    (
        "balance",
        "judge a line against demanded molds per shift",
        "code",
        ("--demand", {"required": True, "type": int}),
    ),
    (
        "report",
        "every active line against one demand",
        ("--demand", {"required": True, "type": int}),
    ),
)


def _balance(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = line_balance.balance(s, a.code, a.demand)
    return result, 0 if result["meets_demand"] else 1


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = line_balance.line_report(s, a.demand)
    flagged = bool(result["without_stations"]) or any(
        not row["meets_demand"] for row in result["lines"]
    )
    return result, 1 if flagged else 0


_ACTIONS: Actions = {
    "add": lambda s, c, a: ok(
        line_balance.create_line(s, c.actor, a.code, a.name, a.shift_minutes, a.downtime_minutes)
    ),
    "show": lambda s, c, a: ok(line_balance.get_line(s, a.code)),
    "list": lambda s, c, a: ok({"lines": line_balance.list_lines(s, a.status)}),
    "set-status": lambda s, c, a: ok(line_balance.set_line_status(s, c.actor, a.code, a.status)),
    "station-add": lambda s, c, a: ok(
        line_balance.add_station(
            s,
            c.actor,
            a.station_code,
            a.code,
            a.sequence,
            a.kind,
            a.cycle_seconds,
            operators=a.operators,
            parallel_units=a.parallel_units,
        )
    ),
    "balance": _balance,
    "report": _report,
}

register = group_register("line", "moulding line balancing", "line_command", _COMMANDS, _ACTIONS)
