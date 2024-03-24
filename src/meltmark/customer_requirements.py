"""Customer-specific requirements: what each customer demands beyond
the base quality system, where it is implemented, and whether the
implementation has been verified and recently reviewed.

A requirement moves identified -> implemented -> verified; waived
needs the customer's written agreement recorded as implementation
evidence. The report flags unimplemented requirements, overdue
reviews, and customers with orders but no CSR review at all.
"""

from typing import Any

from meltmark import customers, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import as_of_date, clean_code, clean_text, parse_date

_TRANSITIONS = {
    "identified": ("implemented", "waived"),
    "implemented": ("verified", "waived"),
    "verified": (),
    "waived": (),
}


def create_requirement(
    store: Store,
    actor: str | None,
    code: str,
    customer_code: str,
    category: str,
    requirement: str,
    source_document: str = "",
    review_due_on: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "requirement code")
    category = specs.check_member(category, specs.CSR_CATEGORIES, "category")
    due = parse_date(review_due_on, "review due on").isoformat() if review_due_on else None
    with store.audited(actor, "create", "customer_requirement", code) as entry:
        customer = customers.get_customer(store, customer_code)
        entry.detail = f"{customer['code']} {category}"
        store.insert_unique(
            "INSERT INTO customer_requirements (code, customer_id, category, "
            "requirement, source_document, review_due_on, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                customer["id"],
                category,
                clean_text(requirement, "requirement"),
                source_document.strip(),
                due,
                entry.actor,
                utc_now(),
            ),
            "customer requirement",
            code,
        )
    return get_requirement(store, code)


def get_requirement(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT r.*, c.code AS customer_code FROM customer_requirements r "
        "JOIN customers c ON c.id = r.customer_id WHERE r.code = ?",
        code,
        "customer requirement",
        "requirement code",
    )


def list_requirements(
    store: Store, customer_code: str | None = None, status: str | None = None
) -> list[dict[str, Any]]:
    customer_id = None
    if customer_code:
        customer_id = customers.get_customer(store, customer_code)["id"]
    return store.filtered(
        "SELECT r.*, c.code AS customer_code FROM customer_requirements r "
        "JOIN customers c ON c.id = r.customer_id",
        [
            ("r.customer_id = ?", customer_id),
            specs.member_filter("r.status = ?", status, specs.CSR_STATUSES, "status"),
        ],
        "c.code, r.category, r.code",
    )


def advance_requirement(
    store: Store,
    actor: str | None,
    code: str,
    status: str,
    implementation: str = "",
    reviewed_on: str | None = None,
) -> dict[str, Any]:
    """Move a requirement along its lifecycle. Implementation text is
    required to leave 'identified'; verification stamps the review."""
    wanted = specs.check_member(status, specs.CSR_STATUSES, "status")
    reviewed = parse_date(reviewed_on, "reviewed on").isoformat() if reviewed_on else None
    with store.audited(actor, "advance", "customer_requirement", code) as entry:
        current = get_requirement(store, code)
        entry.code = current["code"]
        entry.detail = f"{current['status']}->{wanted}"
        if wanted not in _TRANSITIONS[str(current["status"])]:
            raise ConflictError(
                f"requirement {current['code']} is {current['status']}; cannot become {wanted}"
            )
        evidence = implementation.strip() or str(current["implementation"])
        if wanted in ("implemented", "waived") and not evidence:
            raise ValidationError("implementation evidence is required")
        store.conn.execute(
            "UPDATE customer_requirements SET status = ?, implementation = ?, "
            "last_reviewed_on = COALESCE(?, last_reviewed_on) WHERE id = ?",
            (wanted, evidence, reviewed, current["id"]),
        )
    return get_requirement(store, code)


def requirement_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Unimplemented and overdue requirements; customers under order
    with no requirement register entry at all."""
    day = as_of_date(as_of)
    rows = list_requirements(store)
    unimplemented = [row for row in rows if row["status"] == "identified"]
    overdue = [
        row
        for row in rows
        if row["status"] != "waived"
        and row["review_due_on"]
        and parse_date(row["review_due_on"], "review due on") < day
    ]
    ordering = store.rows(
        "SELECT DISTINCT c.code AS customer_code FROM orders o "
        "JOIN customers c ON c.id = o.customer_id "
        "WHERE o.status IN ('confirmed', 'in_production') ORDER BY c.code"
    )
    registered = {str(row["customer_code"]) for row in rows}
    return {
        "as_of": day.isoformat(),
        "total": len(rows),
        "by_status": {s: sum(1 for row in rows if row["status"] == s) for s in specs.CSR_STATUSES},
        "unimplemented": [row["code"] for row in unimplemented],
        "overdue_reviews": [row["code"] for row in overdue],
        "ordering_customers_without_register": [
            row["customer_code"] for row in ordering if str(row["customer_code"]) not in registered
        ],
    }
