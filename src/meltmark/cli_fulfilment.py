"""Fulfilment commands: shipments and order fulfilment reporting."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import fulfilment, on_time_delivery, shipments, specs
from meltmark.cli_common import Handlers, SubParsers, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_grams


def register(
    sub: SubParsers,
) -> Handlers:
    shipment_sub = group_subparsers(
        sub, "shipment", "shipments of finished castings", "shipment_command"
    )
    sadd = shipment_sub.add_parser("add", help="draft a shipment")
    sadd.add_argument("--code", required=True)
    sadd.add_argument("--customer", required=True)
    sadd.add_argument("--carrier", default="")
    sadd.add_argument("--reference", default="")
    line = shipment_sub.add_parser("line-add", help="add QC-accepted castings (packing kg)")
    line.add_argument("code")
    line.add_argument("--lot", required=True)
    line.add_argument("--quantity", required=True, type=int)
    line.add_argument("--packing-kg", default="0")
    shipment_sub.add_parser("show", help="show one shipment with weights").add_argument("code")
    slist = shipment_sub.add_parser("list", help="list shipments")
    slist.add_argument("--status", choices=specs.SHIPMENT_STATUSES)
    slist.add_argument("--customer")
    for name, help_text in (
        ("dispatch", "dispatch a drafted shipment"),
        ("deliver", "confirm delivery"),
        ("cancel", "cancel a draft shipment"),
    ):
        parser = shipment_sub.add_parser(name, help=help_text)
        parser.add_argument("code")
        if name != "cancel":
            parser.add_argument("--at")
    report = shipment_sub.add_parser("fulfilment", help="ordered/produced/accepted/shipped")
    report.add_argument("--as-of", help="YYYY-MM-DD, defaults to today")
    backorder = shipment_sub.add_parser("backorders", help="orders still owed castings")
    backorder.add_argument("--as-of", help="YYYY-MM-DD, defaults to today")
    shipment_sub.add_parser("on-time", help="customer on-time delivery against due dates")
    return {"shipment": _shipment}


def _shipment(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.shipment_command
    if command == "add":
        return ok(
            shipments.create_shipment(
                store, config.actor, args.code, args.customer, args.carrier, args.reference
            )
        )
    if command == "line-add":
        return ok(
            shipments.add_shipment_line(
                store,
                config.actor,
                args.code,
                args.lot,
                args.quantity,
                packing_g=parse_grams(args.packing_kg),
            )
        )
    if command == "show":
        return ok(shipments.get_shipment(store, args.code))
    if command == "list":
        return ok({"shipments": shipments.list_shipments(store, args.status, args.customer)})
    if command == "dispatch":
        return ok(shipments.dispatch_shipment(store, config.actor, args.code, args.at))
    if command == "deliver":
        return ok(shipments.deliver_shipment(store, config.actor, args.code, args.at))
    if command == "cancel":
        return ok(shipments.cancel_shipment(store, config.actor, args.code))
    if command == "fulfilment":
        return ok(fulfilment.fulfilment_report(store, args.as_of))
    if command == "on-time":
        return ok(on_time_delivery.on_time_delivery(store))
    return ok(fulfilment.backorder_report(store, args.as_of))
