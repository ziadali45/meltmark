"""Quality-agreement reporting: what expires soon, which reviews are
overdue, where measured ppm breached its clause, and which customers
with open orders have no active agreement covering them."""

from datetime import timedelta
from typing import Any

from meltmark.errors import ValidationError
from meltmark.store import Store
from meltmark.units import as_of_date


def agreement_report(
    store: Store, as_of: str | None = None, within_days: int = 90
) -> dict[str, Any]:
    """One pass over active agreements as of a day: expiry horizon,
    review-due horizon, latest review outcome per agreement, and
    customers holding open orders without coverage."""
    if within_days < 0:
        raise ValidationError(f"within days must be 0 or more, got {within_days}")
    day = as_of_date(as_of)
    horizon = (day + timedelta(days=within_days)).isoformat()
    expiring = store.rows(
        "SELECT a.code, c.code AS customer_code, a.part_number, a.effective_to "
        "FROM quality_agreements a JOIN customers c ON c.id = a.customer_id "
        "WHERE a.status = 'active' AND a.effective_to IS NOT NULL "
        "AND a.effective_to >= ? AND a.effective_to <= ? "
        "ORDER BY a.effective_to, a.code",
        (day.isoformat(), horizon),
    )
    reviews_due = store.rows(
        "SELECT a.code, c.code AS customer_code, a.review_due_on, "
        "MAX(r.reviewed_on) AS last_reviewed_on "
        "FROM quality_agreements a JOIN customers c ON c.id = a.customer_id "
        "LEFT JOIN agreement_reviews r ON r.agreement_id = a.id "
        "WHERE a.status = 'active' AND a.review_due_on IS NOT NULL "
        "AND a.review_due_on <= ? GROUP BY a.id ORDER BY a.review_due_on, a.code",
        (horizon,),
    )
    breaches = store.rows(
        "SELECT a.code AS agreement_code, r.code AS review_code, r.reviewed_on, "
        "r.measured_ppm, cl.limit_value AS ppm_limit "
        "FROM agreement_reviews r "
        "JOIN quality_agreements a ON a.id = r.agreement_id "
        "LEFT JOIN agreement_clauses cl ON cl.agreement_id = a.id "
        "AND cl.clause_kind = 'ppm_limit' "
        "WHERE r.outcome = 'breach' ORDER BY r.reviewed_on DESC, r.code"
    )
    uncovered = store.rows(
        "SELECT c.code AS customer_code, COUNT(o.id) AS open_orders "
        "FROM customers c JOIN orders o ON o.customer_id = c.id "
        "AND o.status IN ('draft', 'confirmed', 'in_production') "
        "WHERE NOT EXISTS (SELECT 1 FROM quality_agreements a "
        "WHERE a.customer_id = c.id AND a.status = 'active' "
        "AND a.effective_from <= ? "
        "AND (a.effective_to IS NULL OR a.effective_to >= ?)) "
        "GROUP BY c.id ORDER BY c.code",
        (day.isoformat(), day.isoformat()),
    )
    counts = store.aggregate(
        "SELECT "
        "(SELECT COUNT(*) FROM quality_agreements WHERE status = 'active') AS active, "
        "(SELECT COUNT(*) FROM quality_agreements WHERE status = 'draft') AS draft, "
        "(SELECT COUNT(*) FROM agreement_reviews) AS reviews"
    )
    return {
        "as_of": day.isoformat(),
        "within_days": within_days,
        "active_agreements": int(counts["active"]),
        "draft_agreements": int(counts["draft"]),
        "reviews_recorded": int(counts["reviews"]),
        "expiring": expiring,
        "reviews_due": reviews_due,
        "breaches": breaches,
        "uncovered_customers": uncovered,
    }
