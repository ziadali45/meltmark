"""Customer on-time delivery: shipments against order promises.

Each dispatched shipment line is judged against its order's due
date. Customers are ranked by on-time share of castings shipped,
and late lines are named with days late for the delivery review.
"""

from typing import Any

from meltmark.store import Rows, Store
from meltmark.units import parse_date


def on_time_delivery(store: Store) -> dict[str, Any]:
    rows = store.rows(
        "SELECT sh.code AS shipment_code, sh.dispatched_at, "
        "c.code AS customer_code, o.code AS order_code, "
        "o.part_number, o.due_date, sl.quantity "
        "FROM shipment_lines sl "
        "JOIN shipments sh ON sh.id = sl.shipment_id "
        "JOIN customers c ON c.id = sh.customer_id "
        "JOIN orders o ON o.id = sl.order_id "
        "WHERE sh.dispatched_at IS NOT NULL AND o.due_date IS NOT NULL "
        "ORDER BY c.code, sh.dispatched_at, sh.code"
    )
    customers: dict[str, dict[str, Any]] = {}
    late_lines: Rows = []
    for row in rows:
        due = parse_date(str(row["due_date"]), "due date")
        dispatched = parse_date(str(row["dispatched_at"])[:10], "dispatched at")
        days_late = (dispatched - due).days
        entry = customers.setdefault(
            str(row["customer_code"]),
            {
                "customer_code": row["customer_code"],
                "lines": 0,
                "castings": 0,
                "on_time_castings": 0,
                "late_castings": 0,
                "worst_days_late": 0,
            },
        )
        quantity = int(row["quantity"])
        entry["lines"] += 1
        entry["castings"] += quantity
        if days_late > 0:
            entry["late_castings"] += quantity
            entry["worst_days_late"] = max(entry["worst_days_late"], days_late)
            late_lines.append({**row, "days_late": days_late})
        else:
            entry["on_time_castings"] += quantity
    ranked = []
    for entry in customers.values():
        castings = entry["castings"]
        entry["on_time_bp"] = entry["on_time_castings"] * 10_000 // castings if castings else None
        ranked.append(entry)
    ranked.sort(key=lambda entry: (entry["on_time_bp"] is None, entry["on_time_bp"]))
    late_lines.sort(key=lambda row: -int(row["days_late"]))
    return {"customers": ranked, "late_lines": late_lines}
