"""JSON export sections for customer-site modules: consignment
stock accounts and their events. Bundles use business codes,
never row ids, so a bundle can move between databases. Freight
sections join this module as they are built."""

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


_CUSTOMER_EXPORTS = (consignment_sections,)


def customer_sections(store: Store) -> dict[str, Any]:
    """Every customer-site export section, merged in registry order."""
    merged: dict[str, Any] = {}
    for export in _CUSTOMER_EXPORTS:
        merged.update(export(store))
    return merged
