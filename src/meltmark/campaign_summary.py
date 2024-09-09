"""Furnace campaign summary: lining life actually achieved.

Each campaign reports heats run against its limit, refractory
consumption and cost, and whether it ended early. Campaigns still
active near their heat limit are named so relining can be planned.
"""

from typing import Any

from meltmark.store import Store


def campaign_summary(store: Store) -> dict[str, Any]:
    rows = store.rows(
        "SELECT c.code AS campaign_code, c.status, c.started_on, c.ended_on, "
        "c.end_reason, c.start_lining_heats, c.end_lining_heats, "
        "c.heat_limit, f.code AS furnace_code, "
        "(SELECT COALESCE(SUM(rc.mass_g), 0) FROM refractory_consumption rc "
        "WHERE rc.campaign_id = c.id) AS refractory_g, "
        "(SELECT COALESCE(SUM(rc.cost_cents), 0) FROM refractory_consumption rc "
        "WHERE rc.campaign_id = c.id) AS refractory_cost_cents "
        "FROM furnace_campaigns c JOIN furnaces f ON f.id = c.furnace_id "
        "ORDER BY c.started_on, c.code"
    )
    campaigns = []
    near_limit = []
    for row in rows:
        heats_run = None
        if row["end_lining_heats"] is not None:
            heats_run = int(row["end_lining_heats"]) - int(row["start_lining_heats"])
        entry = {**row, "heats_run": heats_run}
        campaigns.append(entry)
        if (
            row["status"] == "active"
            and row["heat_limit"]
            and heats_run is not None
            and heats_run * 10 >= int(row["heat_limit"]) * 9
        ):
            near_limit.append(str(row["campaign_code"]))
    ended = [row for row in campaigns if row["heats_run"] is not None]
    return {
        "campaigns": campaigns,
        "active": sum(1 for row in rows if row["status"] == "active"),
        "near_heat_limit": near_limit,
        "average_heats_per_campaign": (
            sum(int(row["heats_run"]) for row in ended) // len(ended) if ended else None
        ),
        "total_refractory_cost_cents": sum(int(row["refractory_cost_cents"]) for row in rows),
    }
