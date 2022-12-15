"""Furnace campaign commands: refractory, campaigns, lining, power."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import campaigns, specs
from meltmark.cli_common import Handler
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_cents, parse_micrometres


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    group = sub.add_parser("campaign", help="furnace campaigns and refractory")
    gsub = group.add_subparsers(dest="campaign_command", required=True)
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
    return {"campaign": _campaign}


def _campaign(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.campaign_command
    if command == "refractory-add":
        return (
            campaigns.create_refractory(
                store,
                config.actor,
                args.code,
                args.name,
                args.kind,
                cost_cents_per_kg=parse_cents(args.cost_per_kg),
            ),
            0,
        )
    if command == "refractory-list":
        return {"materials": campaigns.list_refractory(store, args.status)}, 0
    if command == "refractory-retire":
        return campaigns.retire_refractory(store, config.actor, args.code), 0
    if command == "refractory-by-kind":
        return {"by_kind": campaigns.refractory_by_kind(store)}, 0
    if command == "start":
        min_tenth = None
        if args.min_thickness_mm:
            min_tenth = parse_micrometres(args.min_thickness_mm) // 100
        return (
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
            ),
            0,
        )
    if command == "show":
        return campaigns.get_campaign(store, args.code), 0
    rows = campaigns.list_campaigns(store, args.furnace, args.status)
    return {"campaigns": rows}, 0
