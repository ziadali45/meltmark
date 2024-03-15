"""Special characteristic commands: register, list, coverage report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import characteristics, specs
from meltmark.cli_common import (
    EMPTY_DEFAULT,
    REQUIRED,
    Actions,
    Command,
    group_register,
    ok,
)
from meltmark.config import Config
from meltmark.store import Store

_COMMANDS: tuple[Command, ...] = (
    (
        "add",
        "declare a special characteristic for a part",
        ("--code", REQUIRED),
        ("--part", REQUIRED),
        ("--name", REQUIRED),
        (
            "--class",
            {"required": True, "dest": "char_class", "choices": specs.CHARACTERISTIC_CLASSES},
        ),
        ("--control-method", {"required": True, "choices": specs.CONTROL_METHODS}),
        ("--reaction-plan", {"required": True, "choices": specs.REACTION_PLANS}),
        ("--specification", EMPTY_DEFAULT),
        ("--source", EMPTY_DEFAULT),
    ),
    ("show", "show one special characteristic", "code"),
    (
        "list",
        "list special characteristics",
        ("--part", EMPTY_DEFAULT),
        ("--class", {"dest": "char_class", "choices": specs.CHARACTERISTIC_CLASSES}),
        ("--status", {"choices": specs.CHARACTERISTIC_STATUSES}),
    ),
    (
        "set-status",
        "activate or retire a characteristic",
        "code",
        ("status", {"choices": specs.CHARACTERISTIC_STATUSES}),
    ),
    ("report", "coverage by part and class; ordered parts without critical named"),
)


def _report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = characteristics.characteristic_report(s)
    return result, 1 if result["ordered_parts_without_critical"] else 0


_ACTIONS: Actions = {
    "add": lambda s, c, a: ok(
        characteristics.create_characteristic(
            s,
            c.actor,
            a.code,
            a.part,
            a.name,
            a.char_class,
            a.control_method,
            a.reaction_plan,
            specification=a.specification,
            source=a.source,
        )
    ),
    "show": lambda s, c, a: ok(characteristics.get_characteristic(s, a.code)),
    "list": lambda s, c, a: ok(
        {
            "characteristics": characteristics.list_characteristics(
                s, a.part or None, a.char_class, a.status
            )
        }
    ),
    "set-status": lambda s, c, a: ok(characteristics.set_status(s, c.actor, a.code, a.status)),
    "report": _report,
}

register = group_register(
    "characteristic",
    "special characteristics register",
    "characteristic_command",
    _COMMANDS,
    _ACTIONS,
)
