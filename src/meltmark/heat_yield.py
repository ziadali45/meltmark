"""Heat yield trend: metal yield per heat in pour order, with the
worst heats named.

Yield is good mass over poured mass. Heats below the foundry floor
are listed with their alloy and furnace so a bad week can be
traced to a furnace, an alloy, or neither.
"""

from typing import Any

from meltmark.store import Store

YIELD_FLOOR_BP = 5500


def heat_yield(store: Store, limit: int = 50) -> dict[str, Any]:
    rows = store.rows(
        "SELECT h.code AS heat_code, h.status, h.poured_g, h.good_g, "
        "h.returns_g, a.code AS alloy_code, f.code AS furnace_code "
        "FROM heats h JOIN alloys a ON a.id = h.alloy_id "
        "JOIN furnaces f ON f.id = h.furnace_id "
        "WHERE h.poured_g IS NOT NULL AND h.poured_g > 0 "
        "ORDER BY h.created_at DESC, h.code DESC LIMIT ?",
        (limit,),
    )
    heats = []
    below_floor = []
    for row in rows:
        yield_bp = int(row["good_g"] or 0) * 10_000 // int(row["poured_g"])
        entry = {**row, "yield_bp": yield_bp}
        heats.append(entry)
        if yield_bp < YIELD_FLOOR_BP:
            below_floor.append(entry)
    total_poured = sum(int(row["poured_g"]) for row in rows)
    total_good = sum(int(row["good_g"] or 0) for row in rows)
    return {
        "heats": heats,
        "overall_yield_bp": total_good * 10_000 // total_poured if total_poured else None,
        "yield_floor_bp": YIELD_FLOOR_BP,
        "below_floor": below_floor,
    }
