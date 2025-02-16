"""Oil analysis commands: open, record metals, report verdict."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import oil, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_COMMANDS: tuple[Command, ...] = (
    (
        "create",
        "open an oil sample",
        ("--code", _REQ),
        ("--machine", _REQ),
        ("--viscosity-milli", {"type": int, "required": True}),
        ("--viscosity-min-milli", {"type": int, "required": True}),
        ("--viscosity-max-milli", {"type": int, "required": True}),
        ("--max-water-ppm", {"type": int, "required": True}),
        ("--metal-limit-ppm", {"type": int, "required": True}),
        ("--sampled-on", _EMPTY),
        ("--water-ppm", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "list",
        "list oil samples",
        ("--machine", _EMPTY),
        ("--status", {"choices": specs.OIL_SAMPLE_STATUSES}),
    ),
    ("show", "show a sample with metals", "code"),
    (
        "metal",
        "record one wear-metal reading",
        ("--code", _REQ),
        ("--sample", _REQ),
        ("--metal", {"required": True, "choices": specs.WEAR_METALS}),
        ("--ppm", {"type": int, "required": True}),
    ),
    ("report-sample", "derive the sample verdict", "code"),
    ("report", "oil analysis report"),
)


def _create(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        oil.create_sample(
            s,
            c.actor,
            a.code,
            a.machine,
            a.viscosity_milli,
            a.viscosity_min_milli,
            a.viscosity_max_milli,
            a.max_water_ppm,
            a.metal_limit_ppm,
            sampled_on=a.sampled_on or None,
            water_ppm=a.water_ppm,
            notes=a.notes,
        )
    )


def _report_sample(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = oil.report_sample(s, c.actor, a.code)
    return result, 0 if result["verdict"] == "normal" else 1


_ACTIONS: Actions = {
    "create": _create,
    "list": lambda s, c, a: ok({"samples": oil.list_samples(s, a.machine or None, a.status)}),
    "show": lambda s, c, a: ok(oil.get_sample(s, a.code)),
    "metal": lambda s, c, a: ok(oil.record_metal(s, c.actor, a.code, a.sample, a.metal, a.ppm)),
    "report-sample": _report_sample,
    "report": lambda s, c, a: ok(oil.oil_report(s)),
}

register = group_register("oil", "lubricant oil analysis", "oil_command", _COMMANDS, _ACTIONS)
