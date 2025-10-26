"""JSON export sections for customer-facing modules: consignment
stock accounts and events, carriers, freight bookings and
claims. Bundles use business codes, never row ids, so a bundle
can move between databases."""

from typing import Any

from meltmark.store import Store


def consignment_sections(store: Store) -> dict[str, Any]:
    return {
        "consignment_accounts": store.rows(
            "SELECT code, customer_code, part_number, site, "
            "unit_price_cents, min_quantity, status, notes, actor, "
            "created_at FROM consignment_accounts ORDER BY code"
        ),
        "consignment_events": store.rows(
            "SELECT e.code, a.code AS account_code, e.kind, "
            "e.quantity, e.event_on, e.reference, e.notes, e.actor, "
            "e.created_at FROM consignment_events e "
            "JOIN consignment_accounts a ON a.id = e.account_id "
            "ORDER BY e.code"
        ),
    }


def freight_sections(store: Store) -> dict[str, Any]:
    return {
        "carriers": store.rows(
            "SELECT code, name, kind, payment_terms_days, "
            "insurance_limit_cents, status, notes, actor, created_at "
            "FROM carriers ORDER BY code"
        ),
        "freight_bookings": store.rows(
            "SELECT b.code, c.code AS carrier_code, b.origin, "
            "b.destination, b.weight_kg, b.quoted_cents, "
            "b.invoiced_cents, b.status, b.booked_on, b.promised_on, "
            "b.delivered_on, b.notes, b.actor, b.created_at "
            "FROM freight_bookings b "
            "JOIN carriers c ON c.id = b.carrier_id ORDER BY b.code"
        ),
        "freight_claims": store.rows(
            "SELECT f.code, b.code AS booking_code, f.kind, "
            "f.claimed_cents, f.recovered_cents, f.status, "
            "f.opened_on, f.settled_on, f.notes, f.actor, f.created_at "
            "FROM freight_claims f "
            "JOIN freight_bookings b ON b.id = f.booking_id ORDER BY f.code"
        ),
    }


def returnable_sections(store: Store) -> dict[str, Any]:
    return {
        "returnable_types": store.rows(
            "SELECT code, kind, deposit_cents, owned, notes, actor, "
            "created_at FROM returnable_types ORDER BY code"
        ),
        "returnable_movements": store.rows(
            "SELECT m.code, t.code AS type_code, m.movement, "
            "m.quantity, m.customer_code, m.moved_on, m.notes, "
            "m.actor, m.created_at FROM returnable_movements m "
            "JOIN returnable_types t ON t.id = m.type_id ORDER BY m.code"
        ),
    }


_CUSTOMER_EXPORTS = (consignment_sections, freight_sections, returnable_sections)


def customer_sections(store: Store) -> dict[str, Any]:
    """Every customer-site export section, merged in registry order."""
    merged: dict[str, Any] = {}
    for export in _CUSTOMER_EXPORTS:
        merged.update(export(store))
    return merged
