"""Alloy mix: what the foundry actually melts, by family and alloy.

Poured and good mass per alloy over all heats, with melt share and
metal yield, so capacity and purchasing decisions use the real mix
rather than the catalogue. Alloys never poured are named.
"""

from typing import Any

from meltmark.store import Store


def alloy_mix(store: Store) -> dict[str, Any]:
    rows = store.rows(
        "SELECT a.code AS alloy_code, a.family, a.status, "
        "COUNT(h.id) AS heats, "
        "COALESCE(SUM(h.poured_g), 0) AS poured_g, "
        "COALESCE(SUM(h.good_g), 0) AS good_g, "
        "COALESCE(SUM(h.returns_g), 0) AS returns_g "
        "FROM alloys a LEFT JOIN heats h ON h.alloy_id = a.id "
        "GROUP BY a.code, a.family, a.status ORDER BY poured_g DESC, a.code"
    )
    total_poured = sum(int(row["poured_g"]) for row in rows)
    families: dict[str, dict[str, int]] = {}
    alloys = []
    never_poured = []
    for row in rows:
        poured = int(row["poured_g"])
        if not poured:
            never_poured.append(str(row["alloy_code"]))
        family = families.setdefault(str(row["family"]), {"heats": 0, "poured_g": 0, "good_g": 0})
        family["heats"] += int(row["heats"])
        family["poured_g"] += poured
        family["good_g"] += int(row["good_g"])
        alloys.append(
            {
                **row,
                "melt_share_bp": poured * 10_000 // total_poured if total_poured else None,
                "metal_yield_bp": (int(row["good_g"]) * 10_000 // poured if poured else None),
            }
        )
    for family in families.values():
        family["melt_share_bp"] = family["poured_g"] * 10_000 // total_poured if total_poured else 0
    return {
        "total_poured_g": total_poured,
        "alloys": alloys,
        "families": families,
        "never_poured": never_poured,
    }
