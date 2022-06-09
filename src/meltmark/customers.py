"""Customers who place casting orders."""

import sqlite3
from typing import Any

from meltmark.errors import ConflictError, NotFoundError
from meltmark.store import Store, utc_now
from meltmark.units import clean_actor, clean_code, clean_text, like_pattern


def create_customer(
    store: Store, actor: str | None, code: str, name: str, contact: str = ""
) -> dict[str, Any]:
    who = clean_actor(actor)
    code = clean_code(code, "customer code")
    name = clean_text(name, "customer name")
    with store.transaction():
        try:
            store.conn.execute(
                "INSERT INTO customers (code, name, contact, created_at) VALUES (?, ?, ?, ?)",
                (code, name, contact.strip(), utc_now()),
            )
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"customer code already exists: {code}") from exc
        store.audit(who, "create", "customer", code)
    return get_customer(store, code)


def get_customer(store: Store, code: str) -> dict[str, Any]:
    code = clean_code(code, "customer code")
    row = store.one("SELECT * FROM customers WHERE code = ?", (code,))
    if row is None:
        raise NotFoundError(f"customer not found: {code}")
    return row


def list_customers(store: Store, search: str | None = None) -> list[dict[str, Any]]:
    return store.rows(
        "SELECT c.*, COUNT(o.id) AS orders FROM customers c "
        "LEFT JOIN orders o ON o.customer_id = c.id "
        "WHERE (? IS NULL OR c.code LIKE ? ESCAPE '\\' OR c.name LIKE ? ESCAPE '\\') "
        "GROUP BY c.id ORDER BY c.code",
        (search, like_pattern(search or ""), like_pattern(search or "")),
    )
