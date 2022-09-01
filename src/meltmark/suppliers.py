"""Suppliers of charge material. A supplier is a business record with a
lead time and payment terms; material lots received against purchase
orders link back to it, while lots received directly keep the free-text
supplier name they always had."""

from typing import Any

from meltmark import specs
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, like_pattern, require_non_negative


def create_supplier(
    store: Store,
    actor: str | None,
    code: str,
    name: str,
    contact: str = "",
    lead_time_days: int = 0,
    payment_terms_days: int = 0,
) -> dict[str, Any]:
    code = clean_code(code, "supplier code")
    name = clean_text(name, "supplier name")
    require_non_negative(lead_time_days, "lead time days")
    require_non_negative(payment_terms_days, "payment terms days")
    with store.mutation(actor) as who:
        store.insert_unique(
            "INSERT INTO suppliers (code, name, contact, lead_time_days, "
            "payment_terms_days, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (code, name, contact.strip(), lead_time_days, payment_terms_days, utc_now()),
            "supplier",
            code,
        )
        store.audit(who, "create", "supplier", code, name)
    return get_supplier(store, code)


def get_supplier(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "supplier code")
    return store.one_or_raise(
        "SELECT * FROM suppliers WHERE code = ?", (cleaned,), "supplier", cleaned
    )


def require_active_supplier(store: Store, code: str) -> dict[str, Any]:
    supplier = get_supplier(store, code)
    if supplier["status"] != "active":
        raise ConflictError(f"supplier {supplier['code']} is inactive")
    return supplier


def list_suppliers(
    store: Store, status: str | None = None, search: str | None = None
) -> list[dict[str, Any]]:
    wanted = specs.check_member(status, specs.SUPPLIER_STATUSES, "status") if status else None
    return store.rows(
        "SELECT s.*, COUNT(DISTINCT po.id) AS purchase_orders, "
        "COUNT(DISTINCT m.id) AS material_lots FROM suppliers s "
        "LEFT JOIN purchase_orders po ON po.supplier_id = s.id "
        "LEFT JOIN material_lots m ON m.supplier_id = s.id "
        "WHERE (? IS NULL OR s.status = ?) "
        "AND (? IS NULL OR s.code LIKE ? ESCAPE '\\' OR s.name LIKE ? ESCAPE '\\') "
        "GROUP BY s.id ORDER BY s.code",
        (wanted, wanted, search, like_pattern(search or ""), like_pattern(search or "")),
    )


def set_supplier_status(store: Store, actor: str | None, code: str, status: str) -> dict[str, Any]:
    wanted = specs.check_member(status, specs.SUPPLIER_STATUSES, "supplier status")
    with store.mutation(actor) as who:
        supplier = get_supplier(store, code)
        if supplier["status"] == wanted:
            raise ConflictError(f"supplier {supplier['code']} is already {wanted}")
        store.conn.execute("UPDATE suppliers SET status = ? WHERE id = ?", (wanted, supplier["id"]))
        store.audit(who, "set_status", "supplier", supplier["code"], wanted)
    return get_supplier(store, code)
