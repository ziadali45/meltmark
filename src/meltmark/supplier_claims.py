"""Supplier cost recovery: claims for sorting, rework, scrap and
line-stop costs caused by nonconforming supply.

A claim is drafted with the amount claimed, submitted to the
supplier, accepted or rejected, then settled with what was actually
recovered — the recovery rate is measured on settled claims, so
optimistic drafting does not flatter the number.
"""

from typing import Any

from meltmark import specs, suppliers
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, date_or_today, require_positive

_TRANSITIONS = {
    "draft": ("submitted",),
    "submitted": ("accepted", "rejected"),
    "accepted": ("settled",),
    "rejected": (),
    "settled": (),
}


def create_claim(
    store: Store,
    actor: str | None,
    code: str,
    supplier_code: str,
    category: str,
    description: str,
    claimed_cents: int,
    opened_on: str | None = None,
    reference: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "claim code")
    category = specs.check_member(category, specs.CLAIM_CATEGORIES, "category")
    require_positive(claimed_cents, "claimed amount")
    with store.audited(actor, "create", "supplier_claim", code) as entry:
        supplier = suppliers.get_supplier(store, supplier_code)
        entry.detail = f"{supplier['code']} {category} {claimed_cents}"
        store.insert_unique(
            "INSERT INTO supplier_claims (code, supplier_id, category, description, "
            "claimed_cents, opened_on, reference, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                supplier["id"],
                category,
                clean_text(description, "description"),
                claimed_cents,
                date_or_today(opened_on, "opened on"),
                reference.strip(),
                entry.actor,
                utc_now(),
            ),
            "supplier claim",
            code,
        )
    return get_claim(store, code)


def get_claim(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT c.*, s.code AS supplier_code FROM supplier_claims c "
        "JOIN suppliers s ON s.id = c.supplier_id WHERE c.code = ?",
        code,
        "supplier claim",
        "claim code",
    )


def list_claims(
    store: Store, supplier_code: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    supplier_id = None
    if supplier_code:
        supplier_id = suppliers.get_supplier(store, supplier_code)["id"]
    return store.filtered(
        "SELECT c.*, s.code AS supplier_code FROM supplier_claims c "
        "JOIN suppliers s ON s.id = c.supplier_id",
        [
            ("c.supplier_id = ?", supplier_id),
            specs.member_filter("c.status = ?", status, specs.CLAIM_STATUSES, "status"),
        ],
        "c.opened_on, c.code",
    )


def advance_claim(
    store: Store,
    actor: str | None,
    code: str,
    status: str,
    recovered_cents: int | None = None,
    on: str | None = None,
) -> dict[str, Any]:
    wanted = specs.check_member(status, specs.CLAIM_STATUSES, "status")
    day = date_or_today(on, "claim date")
    with store.audited(actor, "advance", "supplier_claim", code) as entry:
        claim = get_claim(store, code)
        entry.code = claim["code"]
        entry.detail = f"{claim['status']}->{wanted}"
        if wanted not in _TRANSITIONS[str(claim["status"])]:
            raise ConflictError(
                f"claim {claim['code']} is {claim['status']}; cannot become {wanted}"
            )
        if wanted == "settled":
            if recovered_cents is None or recovered_cents < 0:
                raise ValidationError("settlement needs the recovered amount")
            store.conn.execute(
                "UPDATE supplier_claims SET status = 'settled', "
                "recovered_cents = ?, settled_on = ? WHERE id = ?",
                (recovered_cents, day, claim["id"]),
            )
        elif wanted == "submitted":
            store.conn.execute(
                "UPDATE supplier_claims SET status = 'submitted', submitted_on = ? WHERE id = ?",
                (day, claim["id"]),
            )
        else:
            store.conn.execute(
                "UPDATE supplier_claims SET status = ? WHERE id = ?",
                (wanted, claim["id"]),
            )
    return get_claim(store, code)
