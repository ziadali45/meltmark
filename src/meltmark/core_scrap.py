"""Core shop scrap analysis by machine, recipe and defect reason.

Core scrap hides in batches; grouping good and scrap cores by
machine and recipe, with defect reasons ranked, shows whether
the loss is equipment, sand recipe, or handling.
"""

from typing import Any

from meltmark.store import Store


def _grouped(store: Store, join: str, label: str) -> list[dict[str, Any]]:
    rows = store.rows(
        f"SELECT {label} AS name, COUNT(*) AS batches, "
        "SUM(cp.quantity_good) AS good, SUM(cp.quantity_scrap) AS scrap, "
        "SUM(cp.sand_g) AS sand_g "
        f"FROM core_production cp {join} GROUP BY name"
    )
    for row in rows:
        made = int(row["good"]) + int(row["scrap"])
        row["scrap_bp"] = int(row["scrap"]) * 10_000 // made if made else None
        row["sand_per_good_g"] = int(row["sand_g"]) // int(row["good"]) if row["good"] else None
    rows.sort(key=lambda row: (row["scrap_bp"] is None, -(row["scrap_bp"] or 0)))
    return rows


def core_scrap(store: Store) -> dict[str, Any]:
    by_machine = _grouped(
        store,
        "LEFT JOIN core_machines m ON m.id = cp.machine_id",
        "COALESCE(m.code, '(no machine)')",
    )
    by_recipe = _grouped(
        store,
        "LEFT JOIN core_recipes r ON r.id = cp.recipe_id",
        "COALESCE(r.code, '(no recipe)')",
    )
    defects = store.rows(
        "SELECT reason, SUM(quantity) AS quantity, COUNT(*) AS records "
        "FROM core_defects GROUP BY reason ORDER BY quantity DESC, reason"
    )
    total_defects = sum(int(row["quantity"]) for row in defects)
    for row in defects:
        row["share_bp"] = int(row["quantity"]) * 10_000 // total_defects if total_defects else None
    return {"by_machine": by_machine, "by_recipe": by_recipe, "defects": defects}
