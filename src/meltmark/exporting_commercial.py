"""Bundle export for commercial and scheduling sections (bundle v3).

Rows carry business codes for every reference, mirroring the import
sections in importing_commercial.py field for field."""

from typing import Any

from meltmark.exporting_production import grouped_children
from meltmark.store import Store


def commercial_reference_sections(store: Store) -> dict[str, Any]:
    return {
        "rate_cards": store.rows(
            "SELECT code, name, material_cents_per_kg, energy_milli_kwh_per_kg, "
            "energy_cents_per_kwh, labour_minutes_per_unit, labour_cents_per_minute, "
            "overhead_bp, status, created_at FROM rate_cards ORDER BY code"
        ),
        "suppliers": store.rows(
            "SELECT code, name, contact, lead_time_days, payment_terms_days, status, "
            "created_at FROM suppliers ORDER BY code"
        ),
    }


def quotation_sections(store: Store) -> dict[str, Any]:
    quotations = store.rows(
        "SELECT q.id, q.code, c.code AS customer_code, r.code AS rate_card_code, "
        "q.status, q.valid_until, q.lead_time_days, q.notes, q.decided_at, q.created_at "
        "FROM quotations q JOIN customers c ON c.id = q.customer_id "
        "LEFT JOIN rate_cards r ON r.id = q.rate_card_id ORDER BY q.code"
    )
    lines = grouped_children(
        store,
        "SELECT l.quote_id, l.line_no, l.part_number, l.revision, a.code AS alloy_code, "
        "t.code AS tooling_code, l.quantity, l.casting_weight_g, l.unit_price_cents, "
        "l.tooling_charge_cents, l.lead_time_days, o.code AS order_code "
        "FROM quote_lines l JOIN alloys a ON a.id = l.alloy_id "
        "LEFT JOIN tooling t ON t.id = l.tooling_id "
        "LEFT JOIN orders o ON o.id = l.order_id ORDER BY l.quote_id, l.line_no",
        "quote_id",
    )
    for quotation in quotations:
        quotation["lines"] = lines.get(int(quotation.pop("id")), [])
    return {"quotations": quotations}


def purchasing_sections(store: Store) -> dict[str, Any]:
    orders = store.rows(
        "SELECT po.id, po.code, s.code AS supplier_code, po.status, po.ordered_at, "
        "po.expected_at, po.notes, po.created_at FROM purchase_orders po "
        "JOIN suppliers s ON s.id = po.supplier_id ORDER BY po.code"
    )
    lines = grouped_children(
        store,
        "SELECT l.po_id, l.line_no, l.kind, l.grade, a.code AS alloy_code, "
        "l.quantity_g, l.received_g, l.unit_cost_cents_per_kg, l.delivery_date "
        "FROM po_lines l LEFT JOIN alloys a ON a.id = l.alloy_id "
        "ORDER BY l.po_id, l.line_no",
        "po_id",
    )
    for order in orders:
        order["lines"] = lines.get(int(order.pop("id")), [])
    receipts = store.rows(
        "SELECT g.code, po.code AS purchase_order_code, l.line_no, "
        "m.code AS material_lot_code, g.mass_g, g.cert_ref, g.received_at, "
        "g.actor, g.created_at FROM goods_receipts g "
        "JOIN po_lines l ON l.id = g.po_line_id "
        "JOIN purchase_orders po ON po.id = l.po_id "
        "JOIN material_lots m ON m.id = g.material_lot_id ORDER BY g.code"
    )
    return {"purchase_orders": orders, "goods_receipts": receipts}


def shipment_sections(store: Store) -> dict[str, Any]:
    shipments = store.rows(
        "SELECT s.id, s.code, c.code AS customer_code, s.status, s.carrier, "
        "s.reference, s.dispatched_at, s.delivered_at, s.created_at "
        "FROM shipments s JOIN customers c ON c.id = s.customer_id ORDER BY s.code"
    )
    lines = grouped_children(
        store,
        "SELECT sl.shipment_id, l.code AS lot_code, o.code AS order_code, "
        "sl.quantity, sl.unit_weight_g, sl.packing_g FROM shipment_lines sl "
        "JOIN lots l ON l.id = sl.lot_id JOIN orders o ON o.id = sl.order_id "
        "ORDER BY sl.shipment_id, l.code",
        "shipment_id",
    )
    for shipment in shipments:
        shipment["lines"] = lines.get(int(shipment.pop("id")), [])
    return {"shipments": shipments}
