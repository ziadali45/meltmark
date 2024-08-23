"""Heat size distribution by furnace.

Small heats waste lining and energy; oversized heats risk
holding too long. Poured mass per heat is summarised per furnace
with median and quartiles so charge practice can be tuned.
"""

from typing import Any

from meltmark.store import Store


def _percentile(sorted_values: list[int], pct: int) -> int | None:
    if not sorted_values:
        return None
    index = min(len(sorted_values) - 1, pct * len(sorted_values) // 100)
    return sorted_values[index]


def heat_sizes(store: Store) -> dict[str, Any]:
    rows = store.rows(
        "SELECT f.code AS furnace_code, h.poured_g "
        "FROM heats h JOIN furnaces f ON f.id = h.furnace_id "
        "WHERE h.poured_g IS NOT NULL AND h.poured_g > 0 "
        "ORDER BY f.code, h.poured_g"
    )
    by_furnace: dict[str, list[int]] = {}
    for row in rows:
        by_furnace.setdefault(str(row["furnace_code"]), []).append(int(row["poured_g"]))
    furnaces = []
    for code, sizes in sorted(by_furnace.items()):
        furnaces.append(
            {
                "furnace_code": code,
                "heats": len(sizes),
                "min_g": sizes[0],
                "p25_g": _percentile(sizes, 25),
                "median_g": _percentile(sizes, 50),
                "p75_g": _percentile(sizes, 75),
                "max_g": sizes[-1],
                "mean_g": sum(sizes) // len(sizes),
                "total_poured_g": sum(sizes),
            }
        )
    return {"furnaces": furnaces}
