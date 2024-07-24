"""Inspection plan coverage across ordered part numbers.

Every part number on a live order should carry at least one
active inspection plan for its alloy; part numbers without one
ship on habit. Active plans for part numbers no longer ordered
are stale and listed for cleanup.
"""

from typing import Any

from meltmark.store import Rows, Store

_LIVE_ORDER_STATUSES = ("confirmed", "in_production", "partially_shipped")


def plan_coverage(store: Store) -> dict[str, Any]:
    placeholders = ", ".join("?" for _ in _LIVE_ORDER_STATUSES)
    ordered = store.rows(
        "SELECT o.part_number, o.alloy_id, a.code AS alloy_code, "
        "COUNT(*) AS live_orders, SUM(o.quantity) AS quantity, "
        "(SELECT COUNT(*) FROM inspection_plans ip "
        "WHERE ip.part_number = o.part_number "
        "AND ip.alloy_id = o.alloy_id AND ip.status = 'active') "
        "AS active_plans "
        "FROM orders o JOIN alloys a ON a.id = o.alloy_id "
        f"WHERE o.status IN ({placeholders}) "
        "GROUP BY o.part_number, o.alloy_id ORDER BY o.part_number",
        _LIVE_ORDER_STATUSES,
    )
    uncovered: Rows = []
    covered: Rows = []
    for part in ordered:
        if part["active_plans"]:
            covered.append(part)
        else:
            uncovered.append(part)
    stale = store.rows(
        "SELECT ip.code, ip.part_number, a.code AS alloy_code "
        "FROM inspection_plans ip JOIN alloys a ON a.id = ip.alloy_id "
        "WHERE ip.status = 'active' AND NOT EXISTS ("
        "SELECT 1 FROM orders o WHERE o.part_number = ip.part_number "
        f"AND o.alloy_id = ip.alloy_id AND o.status IN ({placeholders})) "
        "ORDER BY ip.code",
        _LIVE_ORDER_STATUSES,
    )
    total = len(covered) + len(uncovered)
    return {
        "live_part_numbers": total,
        "covered_part_numbers": len(covered),
        "coverage_bp": len(covered) * 10_000 // total if total else None,
        "uncovered": uncovered,
        "stale_plans": stale,
    }
