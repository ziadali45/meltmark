"""Customers who place casting orders."""

from typing import Any

from meltmark.store import Store, utc_now
from meltmark.units import clean_actor, clean_code, clean_text, like_pattern


def create_customer(
    store: Store, actor: str | None, code: str, name: str, contact: str = ""
) -> dict[str, Any]:
    who = clean_actor(actor)
    code = clean_code(code, "customer code")
    name = clean_text(name, "customer name")
    with store.transaction():
        store.insert_unique(
            "INSERT INTO customers (code, name, contact, created_at) VALUES (?, ?, ?, ?)",
            (code, name, contact.strip(), utc_now()),
            "customer",
            code,
        )
        store.audit(who, "create", "customer", code)
    return get_customer(store, code)


def get_customer(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "customer code")
    row = store.one_or_raise("SELECT * FROM customers WHERE code = ?", (code,), "customer", code)
    return row


def list_customers(store: Store, search: str | None = None) -> list[dict[str, Any]]:
    return store.rows(
        "SELECT c.*, COUNT(o.id) AS orders FROM customers c "
        "LEFT JOIN orders o ON o.customer_id = c.id "
        "WHERE (? IS NULL OR c.code LIKE ? ESCAPE '\\' OR c.name LIKE ? ESCAPE '\\') "
        "GROUP BY c.id ORDER BY c.code",
        (search, like_pattern(search or ""), like_pattern(search or "")),
    )
