"""Monthly order intake: castings, mass and value booked.

Intake by month, split by alloy family share, shows whether the
order book is growing and whether the mix is shifting toward
heavier or lighter castings.
"""

from typing import Any

from meltmark.store import Store


def order_intake(store: Store) -> dict[str, Any]:
    months = store.rows(
        "SELECT substr(o.created_at, 1, 7) AS month, COUNT(*) AS orders, "
        "SUM(o.quantity) AS castings, "
        "SUM(o.quantity * o.casting_weight_g) AS mass_g, "
        "SUM(o.quantity * o.unit_price_cents) AS value_cents, "
        "COUNT(DISTINCT o.customer_id) AS customers, "
        "COUNT(DISTINCT o.alloy_id) AS alloys "
        "FROM orders o WHERE o.status != 'cancelled' "
        "GROUP BY month ORDER BY month"
    )
    previous_value: int | None = None
    for row in months:
        castings = int(row["castings"])
        row["avg_casting_g"] = int(row["mass_g"]) // castings if castings else None
        row["value_per_kg_cents"] = (
            int(row["value_cents"]) * 1000 // int(row["mass_g"]) if row["mass_g"] else None
        )
        row["value_change_bp"] = (
            (int(row["value_cents"]) - previous_value) * 10_000 // previous_value
            if previous_value
            else None
        )
        previous_value = int(row["value_cents"])
    return {"months": months}
