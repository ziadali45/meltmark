"""Energy metering and reporting commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import energy, energy_trend, specs
from meltmark.cli_common import Handler, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_cents, parse_kwh


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    msub = group_subparsers(
        sub, "meter", "cumulative energy meter readings per asset", "meter_command"
    )
    add = msub.add_parser("add", help="record a cumulative reading in kWh")
    add.add_argument("--asset-kind", required=True, choices=specs.ASSET_KINDS)
    add.add_argument("--asset", required=True)
    add.add_argument("--reading-kwh", required=True)
    add.add_argument("--at", help="ISO timestamp with offset")
    listing = msub.add_parser("list", help="list meter readings")
    listing.add_argument("--asset-kind", choices=specs.ASSET_KINDS)
    listing.add_argument("--asset")

    esub = group_subparsers(
        sub, "energy", "energy per heat/cycle and cost allocation", "energy_command"
    )
    record = esub.add_parser("record", help="attribute kWh to a heat or treatment cycle")
    record.add_argument("--source", required=True, choices=specs.ENERGY_SOURCES)
    record.add_argument("--code", required=True, help="heat or cycle code")
    record.add_argument("--kwh", required=True)
    record.add_argument("--price-per-kwh", default="0", help="USD per kWh, exact cents")
    record.add_argument("--at", help="ISO timestamp with offset")
    entries = esub.add_parser("list", help="list energy entries")
    entries.add_argument("--source", choices=specs.ENERGY_SOURCES)
    entries.add_argument("--asset")
    for name, help_text in (
        ("per-tonne", "heat energy per tonne of charge by alloy"),
        ("allocation", "energy cost allocated to orders"),
    ):
        report = esub.add_parser(name, help=help_text)
        report.add_argument("--since", help="ISO timestamp with offset, inclusive")
        report.add_argument("--until", help="ISO timestamp with offset, exclusive")
    esub.add_parser("trend", help="monthly heat-energy intensity")
    esub.add_parser("asset-share", help="energy share by asset")
    return {"meter": _meter, "energy": _energy}


def _meter(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.meter_command == "add":
        return ok(
            energy.record_meter(
                store,
                config.actor,
                args.asset_kind,
                args.asset,
                parse_kwh(args.reading_kwh),
                at=args.at,
            )
        )
    return ok({"meter_readings": energy.list_meters(store, args.asset_kind, args.asset)})


def _energy(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.energy_command == "record":
        return ok(
            energy.record_energy(
                store,
                config.actor,
                args.source,
                args.code,
                parse_kwh(args.kwh),
                price_cents_per_kwh=parse_cents(args.price_per_kwh),
                at=args.at,
            )
        )
    if args.energy_command == "list":
        return ok({"energy_entries": energy.list_energy(store, args.source, args.asset)})
    if args.energy_command == "per-tonne":
        return ok(energy.per_tonne(store, args.since, args.until))
    if args.energy_command == "allocation":
        return ok(energy.allocation_by_order(store, args.since, args.until))
    if args.energy_command == "trend":
        return ok(energy_trend.monthly_intensity(store))
    return ok(energy_trend.asset_share(store))
