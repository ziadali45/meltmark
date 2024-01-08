"""Pareto commands: scrap and rework ranked by share, with trend."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import pareto
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_COMMANDS: tuple[Command, ...] = (
    (
        "scrap",
        "scrap Pareto by reason, step, alloy, part or customer",
        (
            "--group-by",
            {"choices": ("reason", "step", "alloy", "part", "customer"), "default": "reason"},
        ),
        ("--since", _EMPTY),
        ("--until", _EMPTY),
    ),
    (
        "rework",
        "rework Pareto by step or reason, ranked by minutes",
        ("--group-by", {"choices": ("step", "reason"), "default": "step"}),
        ("--since", _EMPTY),
        ("--until", _EMPTY),
    ),
    (
        "trend",
        "monthly scrap by reason with share movement between halves",
        ("--months", {"type": int, "default": 6}),
    ),
)


def _scrap(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(pareto.scrap_pareto(s, a.group_by, a.since or None, a.until or None))


def _rework(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(pareto.rework_pareto(s, a.group_by, a.since or None, a.until or None))


_ACTIONS: Actions = {
    "scrap": _scrap,
    "rework": _rework,
    "trend": lambda s, c, a: ok(pareto.scrap_trend(s, a.months)),
}

register = group_register(
    "pareto", "scrap and rework Pareto", "pareto_command", _COMMANDS, _ACTIONS
)
