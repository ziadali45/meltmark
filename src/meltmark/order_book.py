"""Order book due-date risk: live orders against their promises.

Confirmed and in-production orders are bucketed by days to the
due date, with castings and open value per bucket, and overdue
orders named so expediting starts from facts.
"""

from typing import Any

from meltmark.store import Rows, Store
from meltmark.units import as_of_date, parse_date

_BUCKETS = (
    ("overdue", None),
    ("due within 7 days", 7),
    ("due within 30 days", 30),
    ("due later", None),
    ("no due date", None),
)


def _bucket(days_to_due: int | None) -> str:
    if days_to_due is None:
        return "no due date"
    if days_to_due < 0:
        return "overdue"
    if days_to_due <= 7:
        return "due within 7 days"
    if days_to_due <= 30:
        return "due within 30 days"
    return "due later"


def order_book(store: Store, as_of: str | None = None) -> dict[str, Any]:
    book_day = as_of_date(as_of)
    rows = store.rows(
        "SELECT o.code, o.part_number, o.quantity, o.unit_price_cents, "
        "o.due_date, o.status, c.code AS customer_code, "
        "a.code AS alloy_code "
        "FROM orders o JOIN customers c ON c.id = o.customer_id "
        "JOIN alloys a ON a.id = o.alloy_id "
        "WHERE o.status IN ('confirmed', 'in_production') "
        "ORDER BY o.due_date IS NULL, o.due_date, o.code"
    )
    buckets: dict[str, dict[str, Any]] = {
        label: {"bucket": label, "orders": 0, "castings": 0, "value_cents": 0}
        for label, _ in _BUCKETS
    }
    overdue: Rows = []
    for row in rows:
        days_to_due = None
        if row["due_date"]:
            due = parse_date(str(row["due_date"]), "due date")
            days_to_due = (due - book_day).days
        entry = buckets[_bucket(days_to_due)]
        entry["orders"] += 1
        entry["castings"] += int(row["quantity"])
        entry["value_cents"] += int(row["quantity"]) * int(row["unit_price_cents"])
        if days_to_due is not None and days_to_due < 0:
            overdue.append({**row, "days_overdue": -days_to_due})
    overdue.sort(key=lambda row: -int(row["days_overdue"]))
    return {
        "as_of": book_day.isoformat(),
        "live_orders": len(rows),
        "buckets": list(buckets.values()),
        "overdue": overdue,
    }
