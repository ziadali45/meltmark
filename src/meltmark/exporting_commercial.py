"""Bundle export for commercial and scheduling sections (bundle v3).

Rows carry business codes for every reference, mirroring the import
sections in importing_commercial.py field for field."""

from typing import Any

from meltmark.exporting_production import attach_children, grouped_children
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
    return {"quotations": attach_children(quotations, lines, "lines")}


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
    attach_children(orders, lines, "lines")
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
    return {"shipments": attach_children(shipments, lines, "lines")}


def billing_sections(store: Store) -> dict[str, Any]:
    invoices = store.rows(
        "SELECT i.id, i.code, c.code AS customer_code, s.code AS shipment_code, "
        "i.status, i.tax_bp, i.subtotal_cents, i.tax_cents, i.total_cents, "
        "i.issued_at, i.due_date, i.created_at FROM invoices i "
        "JOIN customers c ON c.id = i.customer_id "
        "JOIN shipments s ON s.id = i.shipment_id ORDER BY i.code"
    )
    lines = grouped_children(
        store,
        "SELECT il.invoice_id, l.code AS lot_code, il.quantity, "
        "il.unit_price_cents, il.amount_cents, il.tax_cents "
        "FROM invoice_lines il JOIN shipment_lines sl ON sl.id = il.shipment_line_id "
        "JOIN lots l ON l.id = sl.lot_id ORDER BY il.invoice_id, l.code",
        "invoice_id",
    )
    attach_children(invoices, lines, "lines")
    credit_notes = store.rows(
        "SELECT cn.code, c.code AS customer_code, i.code AS invoice_code, "
        "n.code AS ncr_code, cn.return_ref, cn.amount_cents, cn.reason, "
        "cn.status, cn.created_at FROM credit_notes cn "
        "JOIN customers c ON c.id = cn.customer_id "
        "LEFT JOIN invoices i ON i.id = cn.invoice_id "
        "LEFT JOIN nonconformances n ON n.id = cn.ncr_id ORDER BY cn.code"
    )
    payments = store.rows(
        "SELECT p.id, p.code, c.code AS customer_code, p.amount_cents, p.method, "
        "p.reference, p.received_at, p.created_at FROM payments p "
        "JOIN customers c ON c.id = p.customer_id ORDER BY p.code"
    )
    allocations = grouped_children(
        store,
        "SELECT pa.payment_id, i.code AS invoice_code, pa.amount_cents "
        "FROM payment_allocations pa JOIN invoices i ON i.id = pa.invoice_id "
        "ORDER BY pa.payment_id, i.code",
        "payment_id",
    )
    attach_children(payments, allocations, "allocations")
    return {"invoices": invoices, "credit_notes": credit_notes, "payments": payments}


def scheduling_sections(store: Store) -> dict[str, Any]:
    entries = store.rows(
        "SELECT e.id, e.code, e.kind, e.asset_kind, e.asset_code, "
        "h.code AS heat_code, tc.code AS cycle_code, w.code AS work_order_code, "
        "e.title, e.starts_at, e.ends_at, e.status, e.created_at "
        "FROM schedule_entries e LEFT JOIN heats h ON h.id = e.heat_id "
        "LEFT JOIN treatment_cycles tc ON tc.id = e.cycle_id "
        "LEFT JOIN work_orders w ON w.id = e.work_order_id ORDER BY e.code"
    )
    changes = grouped_children(
        store,
        "SELECT entry_id, old_starts_at, old_ends_at, new_starts_at, new_ends_at, "
        "reason, actor, created_at FROM schedule_changes ORDER BY entry_id, id",
        "entry_id",
    )
    scrap = store.rows(
        "SELECT l.code AS lot_code, e.quantity, e.reason_code, e.step, e.actor, "
        "e.created_at FROM scrap_events e JOIN lots l ON l.id = e.lot_id ORDER BY e.id"
    )
    return {
        "schedule_entries": attach_children(entries, changes, "changes"),
        "scrap_events": scrap,
    }
