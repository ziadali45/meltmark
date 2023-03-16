"""Energy trend: monthly heat-energy intensity, asset share, and
first-half versus second-half intensity change. Intensity is milli-kWh
per tonne of charge, exact integer division with raw totals beside it;
a month with energy but no charge rates nothing and says so.
"""

from typing import Any

from meltmark.store import Store


def monthly_intensity(store: Store) -> dict[str, Any]:
    """Heat energy per tonne of charge by calendar month. Charge is
    summed over distinct heats per month so several entries on one
    heat cannot multiply its charge mass."""
    rows = store.rows(
        "SELECT substr(e.recorded_at, 1, 7) AS month, "
        "COUNT(DISTINCT e.heat_id) AS heats, SUM(e.milli_kwh) AS milli_kwh, "
        "SUM(e.milli_kwh * e.price_cents_per_kwh) AS cost_milli_cents "
        "FROM energy_entries e WHERE e.source_kind = 'heat' "
        "GROUP BY month ORDER BY month"
    )
    charge = {
        row["month"]: int(row["charge_g"])
        for row in store.rows(
            "WITH charged AS ("
            "  SELECT DISTINCT substr(e.recorded_at, 1, 7) AS month, e.heat_id "
            "  FROM energy_entries e WHERE e.source_kind = 'heat'"
            ") SELECT charged.month, SUM(c.mass_g) AS charge_g FROM charged "
            "JOIN charge_lines c ON c.heat_id = charged.heat_id "
            "GROUP BY charged.month"
        )
    }
    for row in rows:
        row["charge_g"] = charge.get(row["month"], 0)
        if row["charge_g"]:
            row["milli_kwh_per_tonne"] = int(row["milli_kwh"]) * 1_000_000 // int(row["charge_g"])
            row["intensity_note"] = "rated"
        else:
            row["milli_kwh_per_tonne"] = None
            row["intensity_note"] = "energy without charge; no intensity"
        row["cost_cents"] = int(row["cost_milli_cents"]) // 1000
    rated = [row for row in rows if row["milli_kwh_per_tonne"] is not None]
    change_bp = None
    if len(rated) >= 2 and rated[0]["milli_kwh_per_tonne"]:
        first = int(rated[0]["milli_kwh_per_tonne"])
        last = int(rated[-1]["milli_kwh_per_tonne"])
        change_bp = (last - first) * 10_000 // first
    return {"months": rows, "month_count": len(rows), "intensity_change_bp": change_bp}


def asset_share(store: Store) -> dict[str, Any]:
    """Energy and cost share by asset, largest consumer first. Shares
    are basis points of total milli-kWh; kinds are never merged."""
    rows = store.rows(
        "SELECT asset_kind, asset_code, COUNT(*) AS entries, "
        "SUM(milli_kwh) AS milli_kwh, "
        "SUM(milli_kwh * price_cents_per_kwh) AS cost_milli_cents "
        "FROM energy_entries GROUP BY asset_kind, asset_code "
        "ORDER BY milli_kwh DESC, asset_code"
    )
    total = sum(int(row["milli_kwh"]) for row in rows)
    for row in rows:
        row["share_bp"] = int(row["milli_kwh"]) * 10_000 // total if total else 0
        row["cost_cents"] = int(row["cost_milli_cents"]) // 1000
    return {"assets": rows, "total_milli_kwh": total, "asset_count": len(rows)}
