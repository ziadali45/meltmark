"""Furnace campaign commands: refractory, campaigns, lining, power."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import campaign_forecast, campaign_life, campaigns, specs
from meltmark.cli_common import Handler, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_cents, parse_grams, parse_micrometres, parse_tenths


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    gsub = group_subparsers(sub, "campaign", "furnace campaigns and refractory", "campaign_command")
    material = gsub.add_parser("refractory-add", help="add a refractory material")
    material.add_argument("--code", required=True)
    material.add_argument("--name", required=True)
    material.add_argument("--kind", required=True, choices=specs.REFRACTORY_KINDS)
    material.add_argument("--cost-per-kg", default="0")
    materials = gsub.add_parser("refractory-list", help="list refractory materials")
    materials.add_argument("--status", choices=specs.REFRACTORY_STATUSES)
    gsub.add_parser("refractory-retire", help="retire a refractory material").add_argument("code")
    gsub.add_parser("refractory-by-kind", help="refractory use by material kind")
    start = gsub.add_parser("start", help="start a furnace lining campaign")
    start.add_argument("--code", required=True)
    start.add_argument("--furnace", required=True)
    start.add_argument("--started-on", required=True)
    start.add_argument("--heat-limit", type=int)
    start.add_argument("--min-thickness-mm")
    start.add_argument("--max-days", type=int)
    start.add_argument("--notes", default="")
    gsub.add_parser("show", help="show one campaign").add_argument("code")
    listing = gsub.add_parser("list", help="list campaigns")
    listing.add_argument("--furnace")
    listing.add_argument("--status", choices=specs.CAMPAIGN_STATUSES)
    use = gsub.add_parser("use", help="record refractory used on a campaign")
    use.add_argument("--code", required=True)
    use.add_argument("--campaign", required=True)
    use.add_argument("--material", required=True)
    use.add_argument("--kind", required=True, choices=specs.REFRACTORY_USE_KINDS)
    use.add_argument("--mass-kg", required=True)
    use.add_argument("--on", required=True, dest="used_on")
    use.add_argument("--cost")
    lining = gsub.add_parser("lining", help="record a lining thickness reading (mm)")
    lining.add_argument("--code", required=True)
    lining.add_argument("--campaign", required=True)
    lining.add_argument("--location", required=True, choices=specs.LINING_LOCATIONS)
    lining.add_argument("--thickness-mm", required=True)
    lining.add_argument("--on", required=True, dest="measured_on")
    gsub.add_parser("lining-status", help="latest lining thickness by location").add_argument(
        "code"
    )
    criteria = gsub.add_parser("criteria", help="judge end-of-campaign criteria")
    criteria.add_argument("code")
    criteria.add_argument("--as-of")
    end = gsub.add_parser("end", help="end a campaign with a reason")
    end.add_argument("code")
    end.add_argument("--ended-on", required=True)
    end.add_argument("--reason", required=True, choices=specs.CAMPAIGN_END_REASONS)
    end.add_argument("--notes", default="")
    power = gsub.add_parser("power", help="record a coil/power-supply reading")
    power.add_argument("--code", required=True)
    power.add_argument("--furnace", required=True)
    power.add_argument("--kind", required=True, choices=specs.POWER_READING_KINDS)
    power.add_argument("--at", required=True, dest="recorded_at")
    power.add_argument("--heat")
    power.add_argument("--voltage-v", type=int)
    power.add_argument("--current-a")
    power.add_argument("--power-kw")
    power.add_argument("--frequency-hz", type=int)
    forecast = gsub.add_parser("forecast", help="project lining and heat limit dates")
    forecast.add_argument("code")
    forecast.add_argument("--as-of", required=True)
    return {"campaign": _campaign}


def _refractory(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int] | None:
    """Refractory material commands (add, list, retire, by-kind);
    None when the command drives campaign life instead. Keeping the
    material catalogue apart from lining life mirrors the domain split
    between campaigns.py and campaign_life.py."""
    command = args.campaign_command
    if command == "refractory-add":
        return ok(
            campaigns.create_refractory(
                store,
                config.actor,
                args.code,
                args.name,
                args.kind,
                cost_cents_per_kg=parse_cents(args.cost_per_kg),
            )
        )
    if command == "refractory-list":
        return ok({"materials": campaigns.list_refractory(store, args.status)})
    if command == "refractory-retire":
        return ok(campaigns.retire_refractory(store, config.actor, args.code))
    if command == "refractory-by-kind":
        return ok({"by_kind": campaigns.refractory_by_kind(store)})
    return None


def _campaign(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.campaign_command
    refractory = _refractory(store, config, args)
    if refractory is not None:
        return refractory
    if command == "start":
        min_tenth = None
        if args.min_thickness_mm:
            min_tenth = parse_micrometres(args.min_thickness_mm) // 100
        return ok(
            campaigns.start_campaign(
                store,
                config.actor,
                args.code,
                args.furnace,
                args.started_on,
                heat_limit=args.heat_limit,
                min_thickness_tenth_mm=min_tenth,
                max_days=args.max_days,
                notes=args.notes,
            )
        )
    if command == "show":
        return ok(campaigns.get_campaign(store, args.code))
    if command == "list":
        return ok({"campaigns": campaigns.list_campaigns(store, args.furnace, args.status)})
    if command == "use":
        return ok(
            campaign_life.record_consumption(
                store,
                config.actor,
                args.code,
                args.campaign,
                args.material,
                args.kind,
                parse_grams(args.mass_kg),
                args.used_on,
                cost_cents=parse_cents(args.cost) if args.cost else None,
            )
        )
    if command == "lining":
        return ok(
            campaign_life.record_lining_reading(
                store,
                config.actor,
                args.code,
                args.campaign,
                args.location,
                parse_tenths(args.thickness_mm, "thickness (mm)"),
                args.measured_on,
            )
        )
    if command == "lining-status":
        return ok(campaign_life.lining_status(store, args.code))
    if command == "criteria":
        judged = campaign_life.end_criteria(store, args.code, as_of=args.as_of)
        return judged, 1 if judged["should_end"] else 0
    if command == "end":
        return ok(
            campaign_life.end_campaign(
                store, config.actor, args.code, args.ended_on, args.reason, notes=args.notes
            )
        )
    if command == "forecast":
        return ok(campaign_forecast.forecast(store, args.code, args.as_of))
    return ok(
        campaign_life.record_power_reading(
            store,
            config.actor,
            args.code,
            args.furnace,
            args.kind,
            args.recorded_at,
            heat_code=args.heat,
            voltage_v=args.voltage_v,
            current_tenth_a=(
                parse_tenths(args.current_a, "current (A)") if args.current_a else None
            ),
            power_tenth_kw=(parse_tenths(args.power_kw, "power (kW)") if args.power_kw else None),
            frequency_hz=args.frequency_hz,
        )
    )
