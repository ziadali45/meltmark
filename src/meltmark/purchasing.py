"""Purchase orders for charge material.

An order is drafted with lines (kind, grade, mass, price per kg, delivery
date), sent to an active supplier, then received against in
goods_receipts.py. Cancelling is only possible before anything arrives;
once material is on the floor the order must be received out or the
shortfall stays visible as partially_received."""

from typing import Any

from meltmark import alloys, specs, supplier_quality, suppliers
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import (
    clean_code,
    parse_date,
    parse_moment,
    require_non_negative,
    require_positive,
)

_SELECT = (
    "SELECT po.*, s.code AS supplier_code, s.name AS supplier_name "
    "FROM purchase_orders po JOIN suppliers s ON s.id = po.supplier_id "
)


def create_purchase_order(
    store: Store,
    actor: str | None,
    code: str,
    supplier_code: str,
    expected_at: str | None = None,
    notes: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "purchase order code")
    expected = parse_date(expected_at, "expected date").isoformat() if expected_at else None
    with store.audited(actor, "create", "purchase_order", code) as entry:
        supplier = suppliers.require_active_supplier(store, supplier_code)
        store.insert_unique(
            "INSERT INTO purchase_orders (code, supplier_id, expected_at, notes, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (code, supplier["id"], expected, notes.strip(), utc_now()),
            "purchase order",
            code,
        )
        entry.detail = f"supplier={supplier['code']}"
    return get_purchase_order(store, code)


def add_po_line(
    store: Store,
    actor: str | None,
    code: str,
    kind: str,
    quantity_g: int,
    unit_cost_cents_per_kg: int = 0,
    grade: str = "",
    alloy_code: str | None = None,
    delivery_date: str | None = None,
) -> dict[str, Any]:
    kind = specs.check_member(kind, specs.MATERIAL_KINDS, "material kind")
    require_positive(quantity_g, "ordered mass")
    require_non_negative(unit_cost_cents_per_kg, "unit cost per kg")
    delivery = parse_date(delivery_date, "delivery date").isoformat() if delivery_date else None
    with store.audited(actor, "add_line", "purchase_order", code) as entry:
        order = _po_row(store, code)
        if order["status"] != "draft":
            raise ConflictError(
                f"purchase order {order['code']} is {order['status']}; lines frozen"
            )
        alloy_id = alloys.require_alloy(store, alloy_code)["id"] if alloy_code else None
        next_no = store.aggregate(
            "SELECT COALESCE(MAX(line_no), 0) + 1 AS n FROM po_lines WHERE po_id = ?",
            (order["id"],),
        )["n"]
        store.conn.execute(
            "INSERT INTO po_lines (po_id, line_no, kind, grade, alloy_id, quantity_g, "
            "unit_cost_cents_per_kg, delivery_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                order["id"],
                next_no,
                kind,
                grade.strip(),
                alloy_id,
                quantity_g,
                unit_cost_cents_per_kg,
                delivery,
            ),
        )
        entry.code, entry.detail = order["code"], f"line {next_no} {kind}"
    return get_purchase_order(store, code)


def _po_row(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(_SELECT + "WHERE po.code = ?", code, "purchase order")


def po_lines(store: Store, po_id: int) -> list[dict[str, Any]]:
    lines = store.rows(
        "SELECT l.*, a.code AS alloy_code FROM po_lines l "
        "LEFT JOIN alloys a ON a.id = l.alloy_id WHERE l.po_id = ? ORDER BY l.line_no",
        (po_id,),
    )
    for line in lines:
        line["outstanding_g"] = int(line["quantity_g"]) - int(line["received_g"])
        ordered_mc = int(line["quantity_g"]) * int(line["unit_cost_cents_per_kg"])
        line["ordered_value_cents"] = ordered_mc // 1000
        line["ordered_value_remainder_milli_cents"] = ordered_mc % 1000
    return lines


def get_purchase_order(store: Store, code: str) -> dict[str, Any]:
    order = _po_row(store, code)
    order["lines"] = po_lines(store, int(order["id"]))
    order["ordered_g"] = sum(int(line["quantity_g"]) for line in order["lines"])
    order["received_g"] = sum(int(line["received_g"]) for line in order["lines"])
    order["allowed_transitions"] = list(specs.PURCHASE_ORDER_TRANSITIONS[order["status"]])
    return order


def list_purchase_orders(
    store: Store, status: str | None = None, supplier_code: str | None = None
) -> list[dict[str, Any]]:
    wanted = specs.check_member(status, specs.PURCHASE_ORDER_STATUSES, "status") if status else None
    supplier = clean_code(supplier_code, "supplier code") if supplier_code else None
    return store.rows(
        "SELECT po.*, s.code AS supplier_code, COUNT(l.id) AS lines, "
        "COALESCE(SUM(l.quantity_g), 0) AS ordered_g, "
        "COALESCE(SUM(l.received_g), 0) AS received_g FROM purchase_orders po "
        "JOIN suppliers s ON s.id = po.supplier_id "
        "LEFT JOIN po_lines l ON l.po_id = po.id "
        "WHERE (? IS NULL OR po.status = ?) AND (? IS NULL OR s.code = ?) "
        "GROUP BY po.id ORDER BY po.code",
        (wanted, wanted, supplier, supplier),
    )


def _checked_po(store: Store, code: str, target: str) -> dict[str, Any]:
    order = get_purchase_order(store, code)
    specs.check_transition(
        "purchase order", order["code"], order["status"], target, specs.PURCHASE_ORDER_TRANSITIONS
    )
    return order


def send_purchase_order(
    store: Store, actor: str | None, code: str, at: str | None = None
) -> dict[str, Any]:
    stamp = at or utc_now()
    parse_moment(stamp, "ordered at")
    with store.audited(actor, "send", "purchase_order", code) as entry:
        order = _checked_po(store, code, "sent")
        if not order["lines"]:
            raise ConflictError(f"purchase order {order['code']} has no lines to send")
        suppliers.require_active_supplier(store, order["supplier_code"])
        supplier_quality.require_approved_supplier(
            store, order["supplier_code"], [line["kind"] for line in order["lines"]]
        )
        store.conn.execute(
            "UPDATE purchase_orders SET status = 'sent', ordered_at = ? WHERE id = ?",
            (stamp, order["id"]),
        )
        entry.code, entry.detail = order["code"], f"supplier={order['supplier_code']}"
    return get_purchase_order(store, code)


def cancel_purchase_order(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    with store.audited(actor, "cancel", "purchase_order", code) as entry:
        order = _checked_po(store, code, "cancelled")
        store.conn.execute(
            "UPDATE purchase_orders SET status = 'cancelled' WHERE id = ?", (order["id"],)
        )
        entry.code = order["code"]
    return get_purchase_order(store, code)
