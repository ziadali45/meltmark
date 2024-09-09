"""Melt treatment commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import melt_treatments, specs
from meltmark.cli_common import REQUIRED, SubParsers, add_command, group_builder, ok
from meltmark.config import Config
from meltmark.store import Store


def _build(grp: SubParsers) -> None:
    add_command(grp, "treat", "record a melt treatment",
                ("--code", REQUIRED), ("--heat", REQUIRED),
                ("--kind", {"required": True, "choices": specs.MELT_TREATMENT_KINDS}),
                ("--agent", REQUIRED), ("--addition-g", {"required": True, "type": int}),
                ("--treated-at", REQUIRED),
                ("--fade-minutes", {"required": True, "type": int}),
                "--ladle")  # fmt: skip
    add_command(grp, "show", "show one treatment", "code")
    add_command(
        grp, "fade-check", "treatments faded at pour time", "heat_code", ("--pour-at", REQUIRED)
    )


def _fade(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    result = melt_treatments.fade_check(store, args.heat_code, args.pour_at)
    return result, 1 if result["faded_kinds"] else 0


register = group_builder(
    "melt",
    "melt treatments and fade",
    "melt_command",
    _build,
    {
        "treat": lambda s, c, a: ok(
            melt_treatments.record_treatment(
                s,
                c.actor,
                a.code,
                a.heat,
                a.kind,
                a.agent,
                a.addition_g,
                a.treated_at,
                a.fade_minutes,
                ladle=a.ladle or "",
            )
        ),
        "show": lambda s, c, a: ok(melt_treatments.get_treatment(s, a.code)),
        "fade-check": _fade,
    },
)
