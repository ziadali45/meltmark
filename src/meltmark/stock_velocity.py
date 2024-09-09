"""Finished-stock movement velocity by month and kind.

Putaways, picks and adjustments per month show whether the
warehouse is flowing or accumulating, and which parts move most.
"""

from typing import Any

from meltmark.store import Store


def stock_velocity(store: Store) -> dict[str, Any]:
    months = store.rows(
        "SELECT substr(created_at, 1, 7) AS month, kind, "
        "COUNT(*) AS movements, SUM(quantity) AS quantity "
        "FROM stock_movements GROUP BY month, kind ORDER BY month, kind"
    )
    by_month: dict[str, dict[str, Any]] = {}
    for row in months:
        entry = by_month.setdefault(
            str(row["month"]), {"month": row["month"], "kinds": {}, "movements": 0}
        )
        entry["kinds"][str(row["kind"])] = {
            "movements": row["movements"],
            "quantity": row["quantity"],
        }
        entry["movements"] += int(row["movements"])
    parts = store.rows(
        "SELECT fs.part_number, COUNT(*) AS movements, "
        "SUM(sm.quantity) AS quantity "
        "FROM stock_movements sm "
        "JOIN finished_stock fs ON fs.id = sm.stock_id "
        "GROUP BY fs.part_number ORDER BY movements DESC, fs.part_number "
        "LIMIT 20"
    )
    return {"months": list(by_month.values()), "busiest_parts": parts}
