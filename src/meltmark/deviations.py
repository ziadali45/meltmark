"""Deviation requests: bounded permission to ship product that does
not fully meet specification.

Approval is bounded by quantity and expiry; using a deviation
consumes quantity and is refused past the limit or after expiry.
The report names approved deviations about to expire or run out,
and requested ones ageing without a customer decision.
"""

from typing import Any

from meltmark import customers
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import (
    as_of_date,
    clean_code,
    clean_text,
    date_or_today,
    parse_date,
    require_positive,
)


def create_deviation(
    store: Store,
    actor: str | None,
    code: str,
    customer_code: str,
    part_number: str,
    description: str,
    quantity_limit: int,
    reason: str = "",
    requested_on: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "deviation code")
    require_positive(quantity_limit, "quantity limit")
    with store.audited(actor, "create", "deviation_request", code) as entry:
        customer = customers.get_customer(store, customer_code)
        entry.detail = f"{customer['code']} {part_number.strip()} x{quantity_limit}"
        store.insert_unique(
            "INSERT INTO deviation_requests (code, customer_id, part_number, "
            "description, reason, quantity_limit, requested_on, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                customer["id"],
                clean_text(part_number, "part number"),
                clean_text(description, "description"),
                reason.strip(),
                quantity_limit,
                date_or_today(requested_on, "requested on"),
                entry.actor,
                utc_now(),
            ),
            "deviation request",
            code,
        )
    return get_deviation(store, code)


def get_deviation(store: Store, code: str) -> dict[str, Any]:
    row = store.by_code(
        "SELECT d.*, c.code AS customer_code FROM deviation_requests d "
        "JOIN customers c ON c.id = d.customer_id WHERE d.code = ?",
        code,
        "deviation request",
        "deviation code",
    )
    row["quantity_remaining"] = int(row["quantity_limit"]) - int(row["quantity_used"])
    return row


def decide_deviation(
    store: Store,
    actor: str | None,
    code: str,
    decision: str,
    decided_by: str,
    expires_on: str | None = None,
    decided_on: str | None = None,
) -> dict[str, Any]:
    if decision not in ("approved", "rejected"):
        raise ValidationError("decision must be approved or rejected")
    expiry = parse_date(expires_on, "expires on").isoformat() if expires_on else None
    if decision == "approved" and not expiry:
        raise ValidationError("an approved deviation needs an expiry date")
    with store.audited(actor, "decide", "deviation_request", code) as entry:
        deviation = get_deviation(store, code)
        entry.code = deviation["code"]
        entry.detail = decision
        if deviation["status"] != "requested":
            raise ConflictError(f"deviation {deviation['code']} is {deviation['status']}")
        store.conn.execute(
            "UPDATE deviation_requests SET status = ?, decided_by = ?, "
            "decided_on = ?, expires_on = ? WHERE id = ?",
            (
                decision,
                clean_text(decided_by, "decided by"),
                date_or_today(decided_on, "decided on"),
                expiry,
                deviation["id"],
            ),
        )
    return get_deviation(store, code)


def use_deviation(
    store: Store, actor: str | None, code: str, quantity: int, on: str | None = None
) -> dict[str, Any]:
    """Consume approved deviation quantity for a shipment."""
    require_positive(quantity, "quantity")
    day = as_of_date(on)
    with store.audited(actor, "use", "deviation_request", code) as entry:
        deviation = get_deviation(store, code)
        entry.code = deviation["code"]
        entry.detail = f"quantity={quantity}"
        if deviation["status"] != "approved":
            raise ConflictError(
                f"deviation {deviation['code']} is {deviation['status']}, not approved"
            )
        if deviation["expires_on"] and parse_date(deviation["expires_on"], "expires") < day:
            raise ConflictError(f"deviation {deviation['code']} expired {deviation['expires_on']}")
        if quantity > int(deviation["quantity_remaining"]):
            raise ValidationError(
                f"only {deviation['quantity_remaining']} remain under deviation {deviation['code']}"
            )
        store.conn.execute(
            "UPDATE deviation_requests SET quantity_used = quantity_used + ? WHERE id = ?",
            (quantity, deviation["id"]),
        )
    return get_deviation(store, code)
