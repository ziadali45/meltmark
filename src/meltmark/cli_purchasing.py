"""Purchasing commands: suppliers, purchase orders, goods receipt."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import goods_receipts, purchasing, specs, supplier_reports, suppliers
from meltmark.cli_common import Handler, parse_assignments
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp, parse_cents, parse_grams


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    supplier = sub.add_parser("supplier", help="charge-material suppliers")
    supplier_sub = supplier.add_subparsers(dest="supplier_command", required=True)
    sadd = supplier_sub.add_parser("add", help="add a supplier")
    sadd.add_argument("--code", required=True)
    sadd.add_argument("--name", required=True)
    sadd.add_argument("--contact", default="")
    sadd.add_argument("--lead-time-days", type=int, default=0)
    sadd.add_argument("--payment-terms-days", type=int, default=0)
    supplier_sub.add_parser("show", help="show one supplier").add_argument("code")
    slist = supplier_sub.add_parser("list", help="list suppliers")
    slist.add_argument("--status", choices=specs.SUPPLIER_STATUSES)
    slist.add_argument("--search")
    sstatus = supplier_sub.add_parser("set-status", help="activate or deactivate a supplier")
    sstatus.add_argument("code")
    sstatus.add_argument("status", choices=specs.SUPPLIER_STATUSES)
    performance = supplier_sub.add_parser("performance", help="spend and lead-time report")
    performance.add_argument("--since")
    performance.add_argument("--until")

    purchase = sub.add_parser("purchase", help="purchase orders and goods receipt")
    purchase_sub = purchase.add_subparsers(dest="purchase_command", required=True)
    padd = purchase_sub.add_parser("add", help="draft a purchase order")
    padd.add_argument("--code", required=True)
    padd.add_argument("--supplier", required=True)
    padd.add_argument("--expected-date")
    padd.add_argument("--notes", default="")
    line = purchase_sub.add_parser("line-add", help="add an order line (kg, USD per kg)")
    line.add_argument("code")
    line.add_argument("--kind", required=True, choices=specs.MATERIAL_KINDS)
    line.add_argument("--mass-kg", required=True)
    line.add_argument("--cost-per-kg", default="0")
    line.add_argument("--grade", default="")
    line.add_argument("--alloy")
    line.add_argument("--delivery-date")
    purchase_sub.add_parser("show", help="show one purchase order").add_argument("code")
    plist = purchase_sub.add_parser("list", help="list purchase orders")
    plist.add_argument("--status", choices=specs.PURCHASE_ORDER_STATUSES)
    plist.add_argument("--supplier")
    send = purchase_sub.add_parser("send", help="send a draft purchase order")
    send.add_argument("code")
    send.add_argument("--at")
    purchase_sub.add_parser("cancel", help="cancel before any receipt").add_argument("code")
    receive = purchase_sub.add_parser("receive", help="receive goods into a material lot (kg)")
    receive.add_argument("code", help="purchase order code")
    receive.add_argument("--line", required=True, type=int)
    receive.add_argument("--receipt-code", required=True)
    receive.add_argument("--lot-code", required=True)
    receive.add_argument("--mass-kg", required=True)
    receive.add_argument("--cert-ref", default="")
    receive.add_argument("--chemistry", nargs="*", metavar="ELEMENT=PCT", default=[])
    receive.add_argument("--reorder-kg", default="0")
    receive.add_argument("--at")
    receipts = purchase_sub.add_parser("receipts", help="list goods receipts")
    receipts.add_argument("--purchase-order")
    return {"supplier": _supplier, "purchase": _purchase}


def _supplier(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.supplier_command == "add":
        return (
            suppliers.create_supplier(
                store,
                config.actor,
                args.code,
                args.name,
                args.contact,
                args.lead_time_days,
                args.payment_terms_days,
            ),
            0,
        )
    if args.supplier_command == "show":
        return suppliers.get_supplier(store, args.code), 0
    if args.supplier_command == "list":
        return {"suppliers": suppliers.list_suppliers(store, args.status, args.search)}, 0
    if args.supplier_command == "performance":
        return supplier_reports.supplier_performance(store, args.since, args.until), 0
    return suppliers.set_supplier_status(store, config.actor, args.code, args.status), 0


def _purchase(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.purchase_command
    if command == "add":
        return (
            purchasing.create_purchase_order(
                store, config.actor, args.code, args.supplier, args.expected_date, args.notes
            ),
            0,
        )
    if command == "line-add":
        return (
            purchasing.add_po_line(
                store,
                config.actor,
                args.code,
                args.kind,
                parse_grams(args.mass_kg),
                parse_cents(args.cost_per_kg),
                grade=args.grade,
                alloy_code=args.alloy,
                delivery_date=args.delivery_date,
            ),
            0,
        )
    if command == "show":
        return purchasing.get_purchase_order(store, args.code), 0
    if command == "list":
        return {
            "purchase_orders": purchasing.list_purchase_orders(store, args.status, args.supplier)
        }, 0
    if command == "send":
        return purchasing.send_purchase_order(store, config.actor, args.code, args.at), 0
    if command == "cancel":
        return purchasing.cancel_purchase_order(store, config.actor, args.code), 0
    if command == "receipts":
        return {"receipts": goods_receipts.list_receipts(store, args.purchase_order)}, 0
    chemistry = {
        element: parse_bp(pct)
        for element, pct in parse_assignments(args.chemistry, "chemistry").items()
    }
    return (
        goods_receipts.receive_goods(
            store,
            config.actor,
            args.receipt_code,
            args.code,
            args.line,
            args.lot_code,
            parse_grams(args.mass_kg),
            cert_ref=args.cert_ref,
            chemistry_bp=chemistry or None,
            reorder_g=parse_grams(args.reorder_kg),
            at=args.at,
        ),
        0,
    )
