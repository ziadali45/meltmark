"""Casting orders: part, revision, quantity, price, and a guarded state
machine. Cross-entity rules are re-read inside the transaction: confirming
an order requires an active alloy and available, alloy-matching tooling."""

from datetime import date
from typing import Any

from meltmark import alloys, customers, engineering, specs, tooling
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import (
    clean_code,
    clean_text,
    like_pattern,
    require_non_negative,
    require_positive,
)

_SELECT = (
    "SELECT o.*, c.code AS customer_code, a.code AS alloy_code, t.code AS tooling_code "
    "FROM orders o JOIN customers c ON c.id = o.customer_id "
    "JOIN alloys a ON a.id = o.alloy_id LEFT JOIN tooling t ON t.id = o.tooling_id "
)


def _with_order_totals(row: dict[str, Any]) -> dict[str, Any]:
    row["total_cents"] = row["quantity"] * row["unit_price_cents"]
    row["total_casting_g"] = row["quantity"] * row["casting_weight_g"]
    row["allowed_transitions"] = list(specs.ORDER_TRANSITIONS[row["status"]])
    return row


def create_order(
    store: Store,
    actor: str | None,
    code: str,
    customer_code: str,
    alloy_code: str,
    part_number: str,
    quantity: int,
    casting_weight_g: int,
    unit_price_cents: int,
    tooling_code: str | None = None,
    revision: str = "A",
    due_date: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "order code")
    part_number = clean_text(part_number, "part number")
    revision = clean_text(revision, "revision").upper()
    require_positive(quantity, "quantity")
    require_positive(casting_weight_g, "casting weight")
    require_non_negative(unit_price_cents, "unit price")
    if due_date is not None:
        try:
            due_date = date.fromisoformat(due_date).isoformat()
        except ValueError as exc:
            raise ValidationError(f"due date must be YYYY-MM-DD, got {due_date!r}") from exc
    with store.audited(actor, "create", "order", code) as entry:
        entry.detail = f"qty={quantity} part={part_number}"
        customer = customers.get_customer(store, customer_code)
        alloy = alloys.require_alloy(store, alloy_code)
        engineering.require_orderable_revision(store, part_number, revision)
        tooling_id: int | None = None
        if tooling_code:
            tool = tooling.get_tooling(store, tooling_code)
            if tool["alloy_id"] is not None and tool["alloy_id"] != alloy["id"]:
                raise ConflictError(
                    f"tooling {tool['code']} is tied to alloy {tool['alloy_code']}, "
                    f"not {alloy['code']}"
                )
            tooling_id = tool["id"]
        store.insert_unique(
            "INSERT INTO orders (code, customer_id, alloy_id, tooling_id, part_number, "
            "revision, quantity, casting_weight_g, unit_price_cents, due_date, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                customer["id"],
                alloy["id"],
                tooling_id,
                part_number,
                revision,
                quantity,
                casting_weight_g,
                unit_price_cents,
                due_date,
                utc_now(),
            ),
            "order",
            code,
        )

    return get_order(store, code)


def get_order(store: Store, code: str) -> dict[str, Any]:
    return _with_order_totals(store.by_code(_SELECT + "WHERE o.code = ?", code, "order"))


def list_orders(
    store: Store, status: str | None = None, search: str | None = None
) -> list[dict[str, Any]]:
    s = specs.check_member(status, specs.ORDER_STATUSES, "status") if status else None
    rows = store.rows(
        _SELECT + "WHERE (? IS NULL OR o.status = ?) "
        "AND (? IS NULL OR o.code LIKE ? ESCAPE '\\' OR o.part_number LIKE ? ESCAPE '\\') "
        "ORDER BY o.code",
        (s, s, search, like_pattern(search or ""), like_pattern(search or "")),
    )
    return [_with_order_totals(r) for r in rows]


def transition(store: Store, actor: str | None, code: str, target: str) -> dict[str, Any]:
    target = specs.check_member(target, specs.ORDER_STATUSES, "status")
    with store.audited(actor, "transition", "order", code) as entry:
        order = get_order(store, code)
        entry.detail = f"{order['status']} -> {target}"
        specs.check_transition(
            "order", order["code"], order["status"], target, specs.ORDER_TRANSITIONS
        )
        if target == "confirmed":
            # Re-read the linked entities inside the lock: they may have been
            # retired or sent for maintenance since the draft was created.
            alloys.require_alloy(store, order["alloy_code"], active=True)
            if order["tooling_code"]:
                tool = tooling.get_tooling(store, order["tooling_code"])
                if tool["status"] != "available":
                    raise ConflictError(
                        f"tooling {tool['code']} is {tool['status']}, not available"
                    )
        store.conn.execute("UPDATE orders SET status = ? WHERE id = ?", (target, order["id"]))
    return get_order(store, code)
