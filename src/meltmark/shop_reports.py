"""Shop-floor summary reports across pattern, core, and campaign areas.

Read-only aggregation: tooling utilisation and remaining life, core
production yield and defect pareto, and campaign health. Rates are exact
basis points computed in SQL integer arithmetic.
"""

from __future__ import annotations

from typing import Any

from meltmark.store import Store


def tooling_utilisation(store: Store) -> dict[str, Any]:
    """Castings produced per tool against expected life, most worn first."""
    rows = store.rows(
        "SELECT t.code AS tooling_code, t.kind, t.status, "
        "COALESCE(SUM(u.castings), 0) AS castings, "
        "p.expected_castings, p.storage_location "
        "FROM tooling t LEFT JOIN tooling_usage u ON u.tooling_id = t.id "
        "LEFT JOIN tooling_profiles p ON p.tooling_id = t.id "
        "GROUP BY t.id ORDER BY castings DESC, t.code"
    )
    tools = []
    for row in rows:
        expected = row["expected_castings"]
        castings = int(row["castings"])
        tools.append(
            {
                **row,
                "life_used_bp": castings * 10_000 // int(expected) if expected else None,
                "remaining_castings": int(expected) - castings if expected else None,
            }
        )
    return {"tools": tools, "tool_count": len(tools)}


def core_yield(store: Store) -> dict[str, Any]:
    """Good/scrap cores and yield by part, worst yield first."""
    rows = store.rows(
        "SELECT part_number, SUM(quantity_good) AS good, "
        "SUM(quantity_scrap) AS scrap, COUNT(*) AS batches "
        "FROM core_production GROUP BY part_number"
    )
    parts = []
    for row in rows:
        good, scrap = int(row["good"]), int(row["scrap"])
        made = good + scrap
        parts.append({**row, "made": made, "yield_bp": good * 10_000 // made if made else 0})
    parts.sort(key=lambda part: (part["yield_bp"], part["part_number"]))
    totals = store.aggregate(
        "SELECT COALESCE(SUM(quantity_good), 0) AS good, "
        "COALESCE(SUM(quantity_scrap), 0) AS scrap FROM core_production"
    )
    made_total = int(totals["good"]) + int(totals["scrap"])
    return {
        "parts": parts,
        "good_total": int(totals["good"]),
        "scrap_total": int(totals["scrap"]),
        "yield_bp": int(totals["good"]) * 10_000 // made_total if made_total else 0,
    }


def core_defect_pareto(store: Store) -> dict[str, Any]:
    """Core defect quantities by reason with cumulative share."""
    rows = store.rows(
        "SELECT reason, SUM(quantity) AS quantity, COUNT(*) AS occurrences "
        "FROM core_defects GROUP BY reason ORDER BY quantity DESC, reason"
    )
    total = sum(int(row["quantity"]) for row in rows)
    pareto = []
    cumulative = 0
    for row in rows:
        cumulative += int(row["quantity"])
        pareto.append(
            {
                **row,
                "share_bp": int(row["quantity"]) * 10_000 // total if total else 0,
                "cumulative_bp": cumulative * 10_000 // total if total else 0,
            }
        )
    return {"reasons": pareto, "total_defects": total}


def campaign_health(store: Store) -> dict[str, Any]:
    """Active campaigns with heats run and latest lining thickness."""
    rows = store.rows(
        "SELECT c.code AS campaign_code, f.code AS furnace_code, c.status, "
        "c.started_on, c.heat_limit, c.min_thickness_tenth_mm, "
        "(SELECT COUNT(*) FROM heats h WHERE h.furnace_id = c.furnace_id "
        "AND h.melted_on >= c.started_on "
        "AND (c.ended_on IS NULL OR h.melted_on <= c.ended_on)) AS heats_run, "
        "(SELECT r.thickness_tenth_mm FROM lining_readings r "
        "WHERE r.campaign_id = c.id ORDER BY r.read_on DESC, r.id DESC "
        "LIMIT 1) AS latest_thickness_tenth_mm "
        "FROM furnace_campaigns c JOIN furnaces f ON f.id = c.furnace_id "
        "ORDER BY c.status, c.code"
    )
    campaigns = []
    for row in rows:
        limit, run = row["heat_limit"], int(row["heats_run"])
        campaigns.append(
            {
                **row,
                "heat_limit_used_bp": run * 10_000 // int(limit) if limit else None,
                "heats_remaining": int(limit) - run if limit else None,
            }
        )
    active = [c for c in campaigns if c["status"] == "active"]
    return {"campaigns": campaigns, "active_count": len(active)}


def shop_summary(store: Store) -> dict[str, Any]:
    """One-screen summary combining the shop-floor reports."""
    tooling = tooling_utilisation(store)
    cores = core_yield(store)
    campaigns = campaign_health(store)
    worn = [t for t in tooling["tools"] if (t["life_used_bp"] or 0) >= 8_000]
    return {
        "tool_count": tooling["tool_count"],
        "tools_over_80pct_life": [t["tooling_code"] for t in worn],
        "core_good_total": cores["good_total"],
        "core_scrap_total": cores["scrap_total"],
        "core_yield_bp": cores["yield_bp"],
        "active_campaigns": campaigns["active_count"],
        "campaigns": campaigns["campaigns"],
    }
