"""Core shop monthly production trend.

Good cores, scrap share and sand per good core by month show
whether the core shop is drifting before moulding feels it.
"""

from typing import Any

from meltmark.store import Store


def core_trend(store: Store) -> dict[str, Any]:
    months = store.rows(
        "SELECT substr(produced_on, 1, 7) AS month, COUNT(*) AS batches, "
        "SUM(quantity_good) AS good, SUM(quantity_scrap) AS scrap, "
        "SUM(sand_g) AS sand_g, COUNT(DISTINCT part_number) AS parts "
        "FROM core_production GROUP BY month ORDER BY month"
    )
    previous_good: int | None = None
    for row in months:
        made = int(row["good"]) + int(row["scrap"])
        row["scrap_bp"] = int(row["scrap"]) * 10_000 // made if made else None
        row["sand_per_good_g"] = int(row["sand_g"]) // int(row["good"]) if row["good"] else None
        row["good_change_bp"] = (
            (int(row["good"]) - previous_good) * 10_000 // previous_good if previous_good else None
        )
        previous_good = int(row["good"])
    return {"months": months}
