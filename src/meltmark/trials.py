"""Sample casting trials: prototype pours judged before production.

The flow is planned -> poured -> submitted -> approved/rejected.
Pouring records how many were poured and how many were good, so
trial yield is visible; a rejection must carry findings, because
"customer said no" without reasons teaches nothing.
"""

from typing import Any

from meltmark import alloys, customers, specs, transitions
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, date_or_today, require_positive

set_trial_status = transitions.status_setter(
    "sample_trial",
    "sample_trials",
    "trial code",
    lambda store, code: get_trial(store, code),
    specs.TRIAL_STATUSES,
)


def create_trial(
    store: Store,
    actor: str | None,
    code: str,
    customer_code: str,
    part_number: str,
    quantity_planned: int,
    alloy_code: str | None = None,
    planned_on: str | None = None,
) -> dict[str, Any]:
    code = clean_code(code, "trial code")
    require_positive(quantity_planned, "quantity planned")
    with store.audited(actor, "create", "sample_trial", code) as entry:
        customer = customers.get_customer(store, customer_code)
        alloy = alloys.get_alloy(store, alloy_code) if alloy_code else None
        entry.detail = f"{customer['code']} {part_number.strip()} x{quantity_planned}"
        store.insert_unique(
            "INSERT INTO sample_trials (code, customer_id, part_number, "
            "alloy_id, quantity_planned, planned_on, actor, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                customer["id"],
                clean_text(part_number, "part number"),
                alloy["id"] if alloy else None,
                quantity_planned,
                date_or_today(planned_on, "planned on"),
                entry.actor,
                utc_now(),
            ),
            "sample trial",
            code,
        )
    return get_trial(store, code)


def get_trial(store: Store, code: str) -> dict[str, Any]:
    return store.by_code(
        "SELECT t.*, c.code AS customer_code, a.code AS alloy_code "
        "FROM sample_trials t JOIN customers c ON c.id = t.customer_id "
        "LEFT JOIN alloys a ON a.id = t.alloy_id WHERE t.code = ?",
        code,
        "sample trial",
        "trial code",
    )


def pour_trial(
    store: Store,
    actor: str | None,
    code: str,
    quantity_poured: int,
    quantity_good: int,
    poured_on: str | None = None,
) -> dict[str, Any]:
    require_positive(quantity_poured, "quantity poured")
    if quantity_good < 0 or quantity_good > quantity_poured:
        raise ValidationError("quantity good must be between 0 and quantity poured")
    with store.audited(actor, "pour", "sample_trial", code) as entry:
        trial = get_trial(store, code)
        entry.code = trial["code"]
        entry.detail = f"poured={quantity_poured} good={quantity_good}"
        if trial["status"] != "planned":
            raise ConflictError(f"trial {trial['code']} is {trial['status']}")
        store.conn.execute(
            "UPDATE sample_trials SET status = 'poured', quantity_poured = ?, "
            "quantity_good = ?, poured_on = ? WHERE id = ?",
            (quantity_poured, quantity_good, date_or_today(poured_on, "poured on"), trial["id"]),
        )
    return get_trial(store, code)


def decide_trial(
    store: Store,
    actor: str | None,
    code: str,
    decision: str,
    findings: str = "",
    decided_on: str | None = None,
) -> dict[str, Any]:
    if decision not in ("approved", "rejected"):
        raise ValidationError("decision must be approved or rejected")
    if decision == "rejected" and not findings.strip():
        raise ValidationError("a rejected trial needs findings")
    with store.audited(actor, "decide", "sample_trial", code) as entry:
        trial = get_trial(store, code)
        entry.code = trial["code"]
        entry.detail = decision
        if trial["status"] != "submitted":
            raise ConflictError(f"trial {trial['code']} is {trial['status']}, not submitted")
        store.conn.execute(
            "UPDATE sample_trials SET status = ?, findings = ?, decided_on = ? WHERE id = ?",
            (decision, findings.strip(), date_or_today(decided_on, "decided on"), trial["id"]),
        )
    return get_trial(store, code)


def trial_report(store: Store) -> dict[str, Any]:
    """Trials by status, yield of poured trials, parts approved."""
    rows = store.rows(
        "SELECT t.*, c.code AS customer_code FROM sample_trials t "
        "JOIN customers c ON c.id = t.customer_id ORDER BY t.planned_on, t.code"
    )
    by_status = {status: 0 for status in specs.TRIAL_STATUSES}
    for row in rows:
        by_status[str(row["status"])] += 1
    poured = sum(int(row["quantity_poured"]) for row in rows)
    good = sum(int(row["quantity_good"]) for row in rows)
    return {
        "total": len(rows),
        "by_status": by_status,
        "trial_yield_bp": good * 10_000 // poured if poured else None,
        "approved_parts": sorted(
            {str(row["part_number"]) for row in rows if row["status"] == "approved"}
        ),
        "awaiting_decision": [row["code"] for row in rows if row["status"] == "submitted"],
    }
