"""Refractory lining commands: campaigns, wear checks, patches, and
the end-of-life report. Money is entered in currency units."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import refractory, specs, units

# Money arguments are parsed to cents through units.
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, group_register, ok
from meltmark.config import Config
from meltmark.store import Store

_COMMANDS: tuple[Command, ...] = (
    (
        "start",
        "start a lining campaign",
        ("--code", _REQ),
        ("--asset-kind", {"required": True, "choices": specs.LINING_ASSET_KINDS}),
        ("--asset", _REQ),
        ("--material", {"required": True, "choices": specs.LINING_MATERIALS}),
        ("--rated-heats", {"required": True, "type": int}),
        ("--initial-thickness-mm", {"required": True, "type": int}),
        ("--min-thickness-mm", {"required": True, "type": int}),
        "--installed-on",
        "--install-cost",
    ),
    (
        "list",
        "list lining campaigns",
        "--asset",
        ("--status", {"choices": specs.LINING_CAMPAIGN_STATUSES}),
    ),
    ("show", "show a campaign with wear and patches", "code"),
    (
        "wear-check",
        "record a zone thickness reading",
        ("--code", _REQ),
        ("--campaign", _REQ),
        ("--zone", {"required": True, "choices": specs.WEAR_ZONES}),
        ("--thickness-mm", {"required": True, "type": int}),
        "--checked-on",
        ("--inspector", _EMPTY),
        ("--note", _EMPTY),
    ),
    (
        "patch",
        "record a lining patch",
        ("--code", _REQ),
        ("--campaign", _REQ),
        ("--kind", {"required": True, "choices": specs.PATCH_KINDS}),
        ("--zone", {"required": True, "choices": specs.WEAR_ZONES}),
        "--patched-on",
        ("--material-kg", {"type": int, "default": 0}),
        ("--life-extension-heats", {"type": int, "default": 0}),
        "--cost",
        ("--note", _EMPTY),
    ),
    (
        "end",
        "close a campaign",
        "code",
        ("--outcome", {"required": True, "choices": ("relined", "failed", "withdrawn")}),
        "--ended-on",
        ("--reason", {"choices": specs.LINING_END_REASONS, "default": ""}),
    ),
    ("forecast", "wear-rate forecast per zone", "code"),
    ("report", "lining end-of-life report", ("--warn-bp", {"type": int, "default": 8_000})),
)


def _wear(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = refractory.record_wear_check(
        s,
        c.actor,
        a.code,
        a.campaign,
        a.zone,
        a.thickness_mm,
        checked_on=a.checked_on,
        inspector=a.inspector,
        note=a.note,
    )
    return result, 1 if result["below_minimum"] else 0


def _refractory_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    result = refractory.lining_report(s, warn_bp=a.warn_bp)
    flagged = bool(result["near_end_of_life"] or result["zones_below_minimum"])
    return result, 1 if flagged else 0


_ACTIONS: Actions = {
    "start": lambda s, c, a: ok(
        refractory.start_campaign(
            s,
            c.actor,
            a.code,
            a.asset_kind,
            a.asset,
            a.material,
            a.rated_heats,
            a.initial_thickness_mm,
            a.min_thickness_mm,
            installed_on=a.installed_on,
            install_cost_cents=units.parse_cents(a.install_cost) if a.install_cost else 0,
        )
    ),
    "list": lambda s, c, a: ok({"campaigns": refractory.list_campaigns(s, a.asset, a.status)}),
    "show": lambda s, c, a: ok(refractory.get_campaign(s, a.code)),
    "wear-check": _wear,
    "patch": lambda s, c, a: ok(
        refractory.record_patch(
            s,
            c.actor,
            a.code,
            a.campaign,
            a.kind,
            a.zone,
            patched_on=a.patched_on,
            material_kg=a.material_kg,
            life_extension_heats=a.life_extension_heats,
            cost_cents=units.parse_cents(a.cost) if a.cost else 0,
            note=a.note,
        )
    ),
    "end": lambda s, c, a: ok(
        refractory.end_campaign(s, c.actor, a.code, a.outcome, ended_on=a.ended_on, reason=a.reason)
    ),
    "forecast": lambda s, c, a: ok(refractory.wear_forecast(s, a.code)),
    "report": _refractory_report,
}

register = group_register(
    "refractory",
    "refractory lining campaigns",
    "refractory_command",
    _COMMANDS,
    _ACTIONS,
)
