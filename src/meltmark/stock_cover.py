"""Finished stock cover against the open order book, by part.

Available finished castings are set against confirmed and
in-production order quantity per part, so parts that must be cast
soon (short cover) and parts overstocked against demand are both
visible in one report.
"""

from typing import Any

from meltmark.store import Store


def stock_cover(store: Store) -> dict[str, Any]:
    rows = store.rows(
        "SELECT part_number, "
        "(SELECT COALESCE(SUM(quantity), 0) FROM finished_stock fs "
        "WHERE fs.part_number = p.part_number AND fs.status = 'available') "
        "AS available, "
        "(SELECT COALESCE(SUM(quantity), 0) FROM orders o "
        "WHERE o.part_number = p.part_number "
        "AND o.status IN ('confirmed', 'in_production')) AS open_demand "
        "FROM (SELECT part_number FROM finished_stock "
        "UNION SELECT part_number FROM orders) p ORDER BY part_number"
    )
    parts = []
    short = []
    overstocked = []
    for row in rows:
        available = int(row["available"])
        demand = int(row["open_demand"])
        cover_bp = available * 10_000 // demand if demand else None
        entry = {**row, "cover_bp": cover_bp, "shortfall": max(demand - available, 0)}
        parts.append(entry)
        if demand and available < demand:
            short.append(str(row["part_number"]))
        if demand and available > demand * 2:
            overstocked.append(str(row["part_number"]))
    return {
        "parts": parts,
        "short_cover_parts": short,
        "overstocked_parts": overstocked,
        "total_available": sum(int(row["available"]) for row in rows),
        "total_open_demand": sum(int(row["open_demand"]) for row in rows),
    }
