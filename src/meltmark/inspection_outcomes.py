"""Inspection outcomes by plan: acceptance where it is decided.

Decided inspections are grouped by plan and part number with
acceptance share and open backlog, so plans that reject often —
or sit undecided — are visible to quality engineering.
"""

from typing import Any

from meltmark.store import Store


def inspection_outcomes(store: Store) -> dict[str, Any]:
    plans = store.rows(
        "SELECT ip.code AS plan_code, ip.part_number, a.code AS alloy_code, "
        "COUNT(i.id) AS inspections, "
        "SUM(i.status = 'accepted') AS accepted, "
        "SUM(i.status = 'rejected') AS rejected, "
        "SUM(i.status = 'open') AS open_count "
        "FROM inspection_plans ip "
        "JOIN alloys a ON a.id = ip.alloy_id "
        "LEFT JOIN inspections i ON i.plan_id = ip.id "
        "GROUP BY ip.code, ip.part_number, a.code"
    )
    for row in plans:
        decided = int(row["accepted"] or 0) + int(row["rejected"] or 0)
        row["decided"] = decided
        row["acceptance_bp"] = int(row["accepted"] or 0) * 10_000 // decided if decided else None
    plans.sort(key=lambda row: (row["acceptance_bp"] is None, row["acceptance_bp"]))
    totals: dict[str, Any] = {
        "plans": len(plans),
        "accepted": sum(int(row["accepted"] or 0) for row in plans),
        "rejected": sum(int(row["rejected"] or 0) for row in plans),
        "open": sum(int(row["open_count"] or 0) for row in plans),
    }
    decided_total = totals["accepted"] + totals["rejected"]
    totals["acceptance_bp"] = (
        totals["accepted"] * 10_000 // decided_total if decided_total else None
    )
    return {"plans": plans, "totals": totals}
