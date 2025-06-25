"""First-article inspection commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import first_article, first_article_disposition, specs
from meltmark.cli_common import EMPTY_DEFAULT as EMPTY_DEFAULT
from meltmark.cli_common import REQUIRED as REQUIRED
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_FAI_COMMANDS: tuple[Command, ...] = (
    (
        "add",
        "open a first-article inspection",
        ("--code", REQUIRED),
        ("--part", REQUIRED),
        ("--reason", {"required": True, "choices": specs.FAI_REASONS}),
        ("--tooling", EMPTY_DEFAULT),
        ("--notes", EMPTY_DEFAULT),
    ),
    ("show", "show an inspection with dimension verdicts", "code"),
    (
        "dimension-add",
        "declare a dimension (micrometres)",
        "code",
        ("--dimension-code", REQUIRED),
        ("--name", REQUIRED),
        ("--nominal-um", {"required": True, "type": int}),
        ("--tolerance-um", {"required": True, "type": int}),
        ("--characteristic", EMPTY_DEFAULT),
    ),
    (
        "measure",
        "record a measured dimension (micrometres)",
        "code",
        ("--measured-um", {"required": True, "type": int}),
    ),
    (
        "dispose",
        "accept, reject or conditionally accept",
        "code",
        ("disposition", {"choices": specs.FAI_DISPOSITIONS}),
        ("--by", REQUIRED),
        ("--on", EMPTY_DEFAULT),
        ("--notes", EMPTY_DEFAULT),
    ),
    ("report", "open inspections and parts without accepted FAI"),
)


def _fai_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = first_article_disposition.fai_report(s)
    return result, 1 if result["ordered_parts_without_accepted_fai"] else 0


_ACTIONS: Actions = {
    "add": lambda s, c, a: ok(
        first_article.create_fai(
            s,
            c.actor,
            a.code,
            a.part,
            a.reason,
            tooling_code=a.tooling or None,
            notes=a.notes,
        )
    ),
    "show": lambda s, c, a: ok(first_article.get_fai(s, a.code)),
    "dimension-add": lambda s, c, a: ok(
        first_article.add_dimension(
            s,
            c.actor,
            a.dimension_code,
            a.code,
            a.name,
            a.nominal_um,
            a.tolerance_um,
            characteristic_code=a.characteristic or None,
        )
    ),
    "measure": lambda s, c, a: ok(
        first_article.measure_dimension(s, c.actor, a.code, a.measured_um)
    ),
    "dispose": lambda s, c, a: ok(
        first_article_disposition.dispose_fai(
            s,
            c.actor,
            a.code,
            a.disposition,
            a.by,
            disposition_on=a.on or None,
            notes=a.notes,
        )
    ),
    "report": _fai_report,
}

register = group_register(
    "fai", "first-article inspections", "fai_command", _FAI_COMMANDS, _ACTIONS
)
