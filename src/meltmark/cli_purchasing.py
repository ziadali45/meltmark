"""Purchasing commands: suppliers, purchase orders, goods receipt."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import (
    goods_receipts,
    purchasing,
    specs,
    supplier_delivery,
    supplier_reports,
    suppliers,
)
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import (
    Actions,
    Handler,
    add_command,
    group_subparsers,
    ok,
    parse_assignments,
)
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp, parse_cents, parse_grams


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    supplier_sub = group_subparsers(sub, "supplier", "charge-material suppliers",
                                    "supplier_command")  # fmt: skip
    add_command(supplier_sub, "add", "add a supplier", ("--code", _REQ), ("--name", _REQ),
                ("--contact", _EMPTY), ("--lead-time-days", {"type": int, "default": 0}),
                ("--payment-terms-days", {"type": int, "default": 0}))  # fmt: skip
    add_command(supplier_sub, "show", "show one supplier", "code")
    add_command(supplier_sub, "list", "list suppliers",
                ("--status", {"choices": specs.SUPPLIER_STATUSES}), "--search")  # fmt: skip
    add_command(supplier_sub, "set-status", "activate or deactivate a supplier", "code",
                ("status", {"choices": specs.SUPPLIER_STATUSES}))  # fmt: skip
    add_command(supplier_sub, "performance", "spend and lead-time report",
                "--since", "--until")  # fmt: skip
    add_command(supplier_sub, "delivery", "delivery adherence by supplier", "--as-of")
    purchase_sub = group_subparsers(sub, "purchase", "purchase orders and goods receipt",
                                    "purchase_command")  # fmt: skip
    add_command(purchase_sub, "add", "draft a purchase order", ("--code", _REQ),
                ("--supplier", _REQ), "--expected-date", ("--notes", _EMPTY))  # fmt: skip
    add_command(purchase_sub, "line-add", "add an order line (kg, USD per kg)", "code",
                ("--kind", {"required": True, "choices": specs.MATERIAL_KINDS}),
                ("--mass-kg", _REQ), ("--cost-per-kg", {"default": "0"}),
                ("--grade", _EMPTY), "--alloy", "--delivery-date")  # fmt: skip
    add_command(purchase_sub, "show", "show one purchase order", "code")
    add_command(purchase_sub, "list", "list purchase orders",
                ("--status", {"choices": specs.PURCHASE_ORDER_STATUSES}),
                "--supplier")  # fmt: skip
    add_command(purchase_sub, "send", "send a draft purchase order", "code", "--at")
    add_command(purchase_sub, "cancel", "cancel before any receipt", "code")
    add_command(purchase_sub, "receive", "receive goods into a material lot (kg)",
                ("code", {"help": "purchase order code"}),
                ("--line", {"required": True, "type": int}), ("--receipt-code", _REQ),
                ("--lot-code", _REQ), ("--mass-kg", _REQ), ("--cert-ref", _EMPTY),
                ("--chemistry", {"nargs": "*", "metavar": "ELEMENT=PCT", "default": []}),
                ("--reorder-kg", {"default": "0"}), "--at")  # fmt: skip
    add_command(purchase_sub, "receipts", "list goods receipts", "--purchase-order")
    return {"supplier": _supplier, "purchase": _purchase}


def _supplier(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _SUPPLIER_ACTIONS[args.supplier_command](store, config, args)


def _purchase(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _PURCHASE_ACTIONS[args.purchase_command](store, config, args)


def _receive(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    chemistry = {
        element: parse_bp(pct)
        for element, pct in parse_assignments(args.chemistry, "chemistry").items()
    }
    return ok(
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
        )
    )


_SUPPLIER_ACTIONS: Actions = {
    "add": lambda s, c, a: ok(
        suppliers.create_supplier(
            s, c.actor, a.code, a.name, a.contact, a.lead_time_days, a.payment_terms_days
        )
    ),
    "show": lambda s, c, a: ok(suppliers.get_supplier(s, a.code)),
    "list": lambda s, c, a: ok({"suppliers": suppliers.list_suppliers(s, a.status, a.search)}),
    "performance": lambda s, c, a: ok(supplier_reports.supplier_performance(s, a.since, a.until)),
    "delivery": lambda s, c, a: ok(supplier_delivery.supplier_delivery(s, a.as_of)),
    "set-status": lambda s, c, a: ok(suppliers.set_supplier_status(s, c.actor, a.code, a.status)),
}
_PURCHASE_ACTIONS: Actions = {
    "add": lambda s, c, a: ok(
        purchasing.create_purchase_order(s, c.actor, a.code, a.supplier, a.expected_date, a.notes)
    ),
    "line-add": lambda s, c, a: ok(
        purchasing.add_po_line(
            s,
            c.actor,
            a.code,
            a.kind,
            parse_grams(a.mass_kg),
            parse_cents(a.cost_per_kg),
            grade=a.grade,
            alloy_code=a.alloy,
            delivery_date=a.delivery_date,
        )
    ),
    "show": lambda s, c, a: ok(purchasing.get_purchase_order(s, a.code)),
    "list": lambda s, c, a: ok(
        {"purchase_orders": purchasing.list_purchase_orders(s, a.status, a.supplier)}
    ),
    "send": lambda s, c, a: ok(purchasing.send_purchase_order(s, c.actor, a.code, a.at)),
    "cancel": lambda s, c, a: ok(purchasing.cancel_purchase_order(s, c.actor, a.code)),
    "receipts": lambda s, c, a: ok({"receipts": goods_receipts.list_receipts(s, a.purchase_order)}),
    "receive": _receive,
}
