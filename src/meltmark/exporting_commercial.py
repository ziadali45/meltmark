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
