"""Furnace campaign commands: refractory, campaigns, lining, power."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import (
    campaign_forecast,
    campaign_life,
    campaign_summary,
    campaigns,
    cli_common,
    specs,
)
from meltmark.cli_common import Actions, Handlers, SubParsers, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_cents, parse_grams, parse_micrometres, parse_tenths

_R = cli_common.REQUIRED
_E = cli_common.EMPTY_DEFAULT
_INT = {"type": int}


def register(
    sub: SubParsers,
) -> Handlers:
    grp = group_subparsers(sub, "campaign", "furnace campaigns and refractory", "campaign_command")
    add_command(
        grp, "refractory-add", "add a refractory material",
        ("--code", _R), ("--name", _R),
        ("--kind", {"required": True, "choices": specs.REFRACTORY_KINDS}),
        ("--cost-per-kg", {"default": "0"}),
    )  # fmt: skip
    add_command(
        grp, "refractory-list", "list refractory materials",
        ("--status", {"choices": specs.REFRACTORY_STATUSES}),
    )  # fmt: skip
    add_command(grp, "refractory-retire", "retire a refractory material", "code")
    add_command(grp, "refractory-by-kind", "refractory use by material kind")
    add_command(
        grp, "start", "start a furnace lining campaign",
        ("--code", _R), ("--furnace", _R), ("--started-on", _R),
        ("--heat-limit", _INT), "--min-thickness-mm", ("--max-days", _INT),
        ("--notes", _E),
    )  # fmt: skip
    add_command(grp, "show", "show one campaign", "code")
    add_command(
        grp, "list", "list campaigns", "--furnace",
        ("--status", {"choices": specs.CAMPAIGN_STATUSES}),
    )  # fmt: skip
    add_command(
        grp, "use", "record refractory used on a campaign",
        ("--code", _R), ("--campaign", _R), ("--material", _R),
        ("--kind", {"required": True, "choices": specs.REFRACTORY_USE_KINDS}),
        ("--mass-kg", _R), ("--on", {"required": True, "dest": "used_on"}),
        "--cost",
    )  # fmt: skip
    add_command(
        grp, "lining", "record a lining thickness reading (mm)",
        ("--code", _R), ("--campaign", _R),
        ("--location", {"required": True, "choices": specs.LINING_LOCATIONS}),
        ("--thickness-mm", _R),
        ("--on", {"required": True, "dest": "measured_on"}),
    )  # fmt: skip
    add_command(grp, "lining-status", "latest lining thickness by location", "code")
    add_command(grp, "criteria", "judge end-of-campaign criteria", "code", "--as-of")
    add_command(
        grp, "end", "end a campaign with a reason", "code",
        ("--ended-on", _R),
        ("--reason", {"required": True, "choices": specs.CAMPAIGN_END_REASONS}),
        ("--notes", _E),
    )  # fmt: skip
    add_command(
        grp, "power", "record a coil/power-supply reading",
        ("--code", _R), ("--furnace", _R),
        ("--kind", {"required": True, "choices": specs.POWER_READING_KINDS}),
        ("--at", {"required": True, "dest": "recorded_at"}), "--heat",
        ("--voltage-v", _INT), "--current-a", "--power-kw",
        ("--frequency-hz", _INT),
    )  # fmt: skip
    add_command(
        grp, "forecast", "project lining and heat limit dates", "code",
        ("--as-of", _R),
    )  # fmt: skip
    add_command(grp, "summary", "campaign lining life and refractory cost")
    return {"campaign": _campaign}


def _campaign(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.campaign_command](store, config, args)


def _start(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    min_tenth = parse_micrometres(a.min_thickness_mm) // 100 if a.min_thickness_mm else None
    return ok(
        campaigns.start_campaign(
            s,
            c.actor,
            a.code,
            a.furnace,
            a.started_on,
            heat_limit=a.heat_limit,
            min_thickness_tenth_mm=min_tenth,
            max_days=a.max_days,
            notes=a.notes,
        )
    )


def _criteria(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    judged = campaign_life.end_criteria(s, a.code, as_of=a.as_of)
    return judged, 1 if judged["should_end"] else 0


def _use(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        campaign_life.record_consumption(
            s,
            c.actor,
            a.code,
            a.campaign,
            a.material,
            a.kind,
            parse_grams(a.mass_kg),
            a.used_on,
            cost_cents=parse_cents(a.cost) if a.cost else None,
        )
    )


def _lining(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        campaign_life.record_lining_reading(
            s,
            c.actor,
            a.code,
            a.campaign,
            a.location,
            parse_tenths(a.thickness_mm, "thickness (mm)"),
            a.measured_on,
        )
    )


def _power(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    return ok(
        campaign_life.record_power_reading(
            s,
            c.actor,
            a.code,
            a.furnace,
            a.kind,
            a.recorded_at,
            heat_code=a.heat,
            voltage_v=a.voltage_v,
            current_tenth_a=parse_tenths(a.current_a, "current (A)") if a.current_a else None,
            power_tenth_kw=parse_tenths(a.power_kw, "power (kW)") if a.power_kw else None,
            frequency_hz=a.frequency_hz,
        )
    )


_ACTIONS: Actions = {
    "refractory-add": lambda s, c, a: ok(
        campaigns.create_refractory(
            s,
            c.actor,
            a.code,
            a.name,
            a.kind,
            cost_cents_per_kg=parse_cents(a.cost_per_kg),
        )
    ),
    "refractory-list": lambda s, c, a: ok({"materials": campaigns.list_refractory(s, a.status)}),
    "refractory-retire": lambda s, c, a: ok(campaigns.retire_refractory(s, c.actor, a.code)),
    "refractory-by-kind": lambda s, c, a: ok({"by_kind": campaigns.refractory_by_kind(s)}),
    "start": _start,
    "show": lambda s, c, a: ok(campaigns.get_campaign(s, a.code)),
    "list": lambda s, c, a: ok({"campaigns": campaigns.list_campaigns(s, a.furnace, a.status)}),
    "use": _use,
    "lining": _lining,
    "lining-status": lambda s, c, a: ok(campaign_life.lining_status(s, a.code)),
    "criteria": _criteria,
    "end": lambda s, c, a: ok(
        campaign_life.end_campaign(s, c.actor, a.code, a.ended_on, a.reason, notes=a.notes)
    ),
    "forecast": lambda s, c, a: ok(campaign_forecast.forecast(s, a.code, a.as_of)),
    "power": _power,
    "summary": lambda s, c, a: ok(campaign_summary.campaign_summary(s)),
}
