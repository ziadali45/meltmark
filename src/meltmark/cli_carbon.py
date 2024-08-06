"""Carbon commands: dated emission factors per asset kind, monthly
intensity targets, and the CO2 report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import carbon, carbon_report, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_COMMANDS: tuple[Command, ...] = (
    (
        "factor-set",
        "declare a dated emission factor",
        ("--code", _REQ),
        ("--asset-kind", {"required": True, "choices": specs.ASSET_KINDS}),
        ("--source", {"required": True, "choices": specs.CARBON_SOURCES}),
        ("--factor-g-per-kwh", {"required": True, "type": int}),
        ("--effective-from", _REQ),
        ("--note", _EMPTY),
    ),
    ("factor-list", "list emission factors", ("--asset-kind", {"choices": specs.ASSET_KINDS})),
    (
        "target-set",
        "set a monthly intensity target",
        ("--code", _REQ),
        ("--period", _REQ),
        ("--target-kg-per-tonne", {"required": True, "type": int}),
        ("--note", _EMPTY),
    ),
    ("report", "monthly CO2 report", ("--period", _REQ)),
)


def _carbon_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = carbon_report.period_report(s, a.period)
    flagged = bool(result["over_target"] or result["unpriced_asset_kinds"])
    return result, 1 if flagged else 0


_ACTIONS: Actions = {
    "factor-set": lambda s, c, a: ok(
        carbon.set_factor(
            s,
            c.actor,
            a.code,
            a.asset_kind,
            a.source,
            a.factor_g_per_kwh,
            a.effective_from,
            note=a.note,
        )
    ),
    "factor-list": lambda s, c, a: ok({"factors": carbon.list_factors(s, a.asset_kind)}),
    "target-set": lambda s, c, a: ok(
        carbon.set_target(s, c.actor, a.code, a.period, a.target_kg_per_tonne, note=a.note)
    ),
    "report": _carbon_report,
}

register = group_register("carbon", "carbon accounting", "carbon_command", _COMMANDS, _ACTIONS)
