"""Charge-material inventory commands."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import materials, specs
from meltmark.cli_common import Handler, parse_assignments
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp, parse_cents, parse_grams


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    material = sub.add_parser("material", help="charge-material lots and stock")
    msub = material.add_subparsers(dest="material_command", required=True)
    add = msub.add_parser("add", help="receive a material lot (mass in kg)")
    add.add_argument("--code", required=True)
    add.add_argument("--kind", required=True, choices=specs.MATERIAL_KINDS)
    add.add_argument("--supplier", required=True)
    add.add_argument("--mass-kg", required=True)
    add.add_argument("--cost-per-kg", default="0", help="USD per kg, exact cents")
    add.add_argument("--grade", default="")
    add.add_argument("--alloy", help="tie the lot to one alloy")
    add.add_argument("--reorder-kg", default="0")
    add.add_argument("--received-at", help="ISO timestamp with offset")
    add.add_argument("--chemistry", nargs="*", default=[], metavar="ELEMENT=PCT")
    msub.add_parser("show", help="show one lot with chemistry and consumptions").add_argument(
        "code"
    )
    listing = msub.add_parser("list", help="list material lots, oldest first")
    listing.add_argument("--kind", choices=specs.MATERIAL_KINDS)
    listing.add_argument("--alloy")
    listing.add_argument("--low", action="store_true", help="only lots at/below reorder level")
    adjust = msub.add_parser("adjust", help="stocktake correction in kg (may be negative)")
    adjust.add_argument("code")
    adjust.add_argument("--delta-kg", required=True)
    adjust.add_argument("--reason", required=True)
    charge = msub.add_parser("charge", help="charge a planned heat from stock (kg)")
    charge.add_argument("--heat", required=True)
    charge.add_argument("--mass-kg", required=True)
    charge.add_argument("--kind", choices=specs.MATERIAL_KINDS, help="FIFO across this kind")
    charge.add_argument("--lot", help="draw from this named lot instead")
    msub.add_parser("report", help="stock by kind, valuation, and low-stock lots")
    return {"material": _material}


def _material(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.material_command == "add":
        chemistry = {
            element: parse_bp(pct)
            for element, pct in parse_assignments(args.chemistry, "chemistry").items()
        }
        return (
            materials.create_lot(
                store,
                config.actor,
                args.code,
                args.kind,
                args.supplier,
                parse_grams(args.mass_kg),
                cost_cents_per_kg=parse_cents(args.cost_per_kg),
                grade=args.grade,
                alloy_code=args.alloy,
                reorder_g=parse_grams(args.reorder_kg),
                received_at=args.received_at,
                chemistry_bp=chemistry,
            ),
            0,
        )
    if args.material_command == "show":
        return materials.get_lot(store, args.code), 0
    if args.material_command == "list":
        lots = materials.list_lots(store, args.kind, args.alloy, low_only=args.low)
        return {"material_lots": lots}, 0
    if args.material_command == "adjust":
        return (
            materials.adjust_lot(
                store, config.actor, args.code, parse_grams(args.delta_kg), args.reason
            ),
            0,
        )
    if args.material_command == "charge":
        return (
            materials.charge_from_stock(
                store,
                config.actor,
                args.heat,
                parse_grams(args.mass_kg),
                kind=args.kind,
                lot_code=args.lot,
            ),
            0,
        )
    return materials.stock_report(store), 0
