"""Warranty analysis: customer-reported field failures investigated
to acceptance or rejection. Confirmed quantity never exceeds the
claimed quantity, cost lands only on accepted claims, and rejection
needs a resolution note. Pareto by failure mode, cost by part and
customer, and a monthly trend turn claims into engineering input."""

from typing import Any

from meltmark import customers, specs
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import (
    clean_code,
    clean_text,
    parse_date,
    require_non_negative,
    require_positive,
)

_TRANSITIONS = {
    "open": {"investigating", "accepted", "rejected"},
    "investigating": {"accepted", "rejected"},
    "accepted": {"closed"},
    "rejected": {"closed"},
    "closed": set(),
}


def register_claim(
    store: Store,
    actor: str | None,
    code: str,
    customer_code: str,
    part_number: str,
    failure_mode: str,
    quantity_claimed: int,
    reported_on: str | None = None,
    heat_code: str = "",
) -> dict[str, Any]:
    mode = specs.check_member(failure_mode, specs.FAILURE_MODES, "failure mode")
    require_positive(quantity_claimed, "claimed quantity")
    customer = customers.get_customer(store, customer_code)
    stamp = parse_date(reported_on, "reported on").isoformat() if reported_on else utc_now()[:10]
    cleaned = clean_code(code, "warranty claim code")
    store.insert_audited(
        actor,
        "warranty_claim",
        cleaned,
        f"customer={customer['code']} part={part_number} mode={mode} qty={quantity_claimed}",
        "warranty_claims",
        {
            "code": cleaned,
            "customer_id": customer["id"],
            "part_number": clean_text(part_number, "part number"),
            "failure_mode": mode,
            "quantity_claimed": quantity_claimed,
            "heat_code": heat_code.strip(),
            "reported_on": stamp,
        },
        "warranty claim",
    )
    return get_claim(store, cleaned)


def get_claim(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT w.*, c.code AS customer_code FROM warranty_claims w "
        "JOIN customers c ON c.id = w.customer_id WHERE w.code = ?",
        code, "warranty claim", "warranty claim code",
    )  # fmt: skip


def list_claims(
    store: Store, status: str | None = None, customer_code: str | None = None
) -> list[dict[str, Any]]:
    customer_id = customers.get_customer(store, customer_code)["id"] if customer_code else None
    return store.filtered(
        "SELECT w.*, c.code AS customer_code FROM warranty_claims w "
        "JOIN customers c ON c.id = w.customer_id",
        [
            specs.member_filter("w.status = ?", status, specs.WARRANTY_STATUSES, "status"),
            ("w.customer_id = ?", customer_id),
        ],
        "w.reported_on DESC, w.code",
    )


def decide_claim(
    store: Store,
    actor: str | None,
    code: str,
    status: str,
    quantity_confirmed: int = 0,
    claim_cost_cents: int = 0,
    resolution: str = "",
    closed_on: str | None = None,
) -> dict[str, Any]:
    wanted = specs.check_member(status, specs.WARRANTY_STATUSES, "warranty status")
    require_non_negative(quantity_confirmed, "confirmed quantity")
    require_non_negative(claim_cost_cents, "claim cost")
    with store.audited(actor, "decide", "warranty_claim", code) as entry:
        claim = get_claim(store, code)
        entry.code = claim["code"]
        if wanted not in _TRANSITIONS[claim["status"]]:
            raise ConflictError(
                f"warranty claim {claim['code']} cannot move {claim['status']} -> {wanted}"
            )
        if quantity_confirmed > int(claim["quantity_claimed"]):
            raise ConflictError(
                f"confirmed {quantity_confirmed} exceeds claimed "
                f"{claim['quantity_claimed']} on {claim['code']}"
            )
        if wanted == "accepted" and quantity_confirmed == 0:
            raise ConflictError("accepting a claim needs a confirmed quantity")
        if wanted == "rejected" and not resolution.strip():
            raise ConflictError("rejecting a claim needs a resolution note")
        entry.detail = f"status={wanted} confirmed={quantity_confirmed} cost={claim_cost_cents}"
        stamp = (
            parse_date(closed_on, "closed on").isoformat()
            if closed_on
            else (utc_now()[:10] if wanted == "closed" else claim["closed_on"])
        )
        store.conn.execute(
            "UPDATE warranty_claims SET status = ?, quantity_confirmed = ?, "
            "claim_cost_cents = ?, resolution = ?, closed_on = ? WHERE id = ?",
            (
                wanted,
                quantity_confirmed or int(claim["quantity_confirmed"]),
                claim_cost_cents or int(claim["claim_cost_cents"]),
                resolution.strip() or claim["resolution"],
                stamp,
                claim["id"],
            ),
        )
    return get_claim(store, code)
