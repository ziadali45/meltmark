"""Special characteristic commands: register, list, coverage report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import characteristics, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, SubParsers, add_command, group_builder, ok
from meltmark.config import Config
from meltmark.store import Store


def _build(grp: SubParsers) -> None:
    add_command(grp, "add", "declare a special characteristic for a part",
                ("--code", _REQ), ("--part", _REQ), ("--name", _REQ),
                ("--class", {"required": True, "dest": "char_class",
                             "choices": specs.CHARACTERISTIC_CLASSES}),
                ("--control-method",
                 {"required": True, "choices": specs.CONTROL_METHODS}),
                ("--reaction-plan",
                 {"required": True, "choices": specs.REACTION_PLANS}),
                ("--specification", _EMPTY), ("--source", _EMPTY))  # fmt: skip
    add_command(grp, "show", "show one special characteristic", "code")
    add_command(grp, "list", "list special characteristics", ("--part", _EMPTY),
                ("--class", {"dest": "char_class",
                             "choices": specs.CHARACTERISTIC_CLASSES}),
                ("--status", {"choices": specs.CHARACTERISTIC_STATUSES}))  # fmt: skip
    add_command(grp, "set-status", "activate or retire a characteristic", "code",
                ("status", {"choices": specs.CHARACTERISTIC_STATUSES}))  # fmt: skip
    add_command(grp, "report", "coverage by part and class")


def _characteristic_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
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
    "report": _characteristic_report,
}

register = group_builder(
    "characteristic",
    "special characteristics register",
    "characteristic_command",
    _build,
    _ACTIONS,
)
