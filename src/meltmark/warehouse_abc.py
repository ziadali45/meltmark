"""ABC classification of finished stock by value, to aim cycle
counts where the money is: A lines carry the first 80% of stock
value, B the next 15%, C the rest. Suggested count intervals follow
the class, and bins holding A stock are named for the next count.
"""

from typing import Any

from meltmark.store import Store

# Suggested days between counts per class.
COUNT_INTERVAL_DAYS = {"A": 30, "B": 90, "C": 180}


def abc_report(store: Store) -> dict[str, Any]:
    """Classify every stocked line by cumulative value share.

    Lines with no unit cost carry no value and land in C; they are
    counted in the totals so the report never hides uncosted stock.
    """
    rows = store.rows(
        "SELECT f.code, f.part_number, f.revision, f.quantity, "
        "f.unit_cost_cents, b.code AS bin_code, "
        "f.quantity * f.unit_cost_cents AS value_cents "
        "FROM finished_stock f JOIN warehouse_bins b ON b.id = f.bin_id "
        "WHERE f.quantity > 0 ORDER BY value_cents DESC, f.code"
    )
    total_value = sum(int(row["value_cents"]) for row in rows)
    cumulative = 0
    classes: dict[str, dict[str, int]] = {
        name: {"lines": 0, "units": 0, "value_cents": 0} for name in "ABC"
    }
    for row in rows:
        share_before = cumulative * 10_000 // total_value if total_value else 10_000
        cumulative += int(row["value_cents"])
        row["value_share_bp"] = (
            int(row["value_cents"]) * 10_000 // total_value if total_value else 0
        )
        row["cumulative_bp"] = cumulative * 10_000 // total_value if total_value else 0
        row["abc_class"] = "A" if share_before < 8_000 else "B" if share_before < 9_500 else "C"
        row["count_interval_days"] = COUNT_INTERVAL_DAYS[row["abc_class"]]
        bucket = classes[row["abc_class"]]
        bucket["lines"] += 1
        bucket["units"] += int(row["quantity"])
        bucket["value_cents"] += int(row["value_cents"])
    a_bins = sorted({str(row["bin_code"]) for row in rows if row["abc_class"] == "A"})
    return {
        "total_lines": len(rows),
        "total_units": sum(int(row["quantity"]) for row in rows),
        "total_value_cents": total_value,
        "uncosted_lines": sum(1 for row in rows if not row["unit_cost_cents"]),
        "classes": classes,
        "a_bins": a_bins,
        "lines": rows,
    }
