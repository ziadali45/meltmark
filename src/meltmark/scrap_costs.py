"""What scrap and rework cost, by reason, alloy and period.

Every scrap quantity is an event with a reason and the step it was found
at. Its cost is built from the lot's own heat: material at the heat's
charge cost per gram of required metal, energy at the heat's recorded
energy per gram, and labour for the route minutes the lot had already
absorbed when the casting was scrapped. Rework is any route step beyond
the first attempt; first-pass yield counts lots that finished with no
rework and no scrap."""

from typing import Any

from meltmark import energy, rate_cards
from meltmark.errors import ValidationError
from meltmark.store import Store, utc_now


def record_scrap_event(
    store: Store,
    lot_id: int,
    quantity: int,
    reason_code: str,
    step: str,
    actor: str,
    at: str | None = None,
) -> None:
    store.conn.execute(
        "INSERT INTO scrap_events (lot_id, quantity, reason_code, step, actor, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (lot_id, quantity, reason_code, step, actor, at or utc_now()),
    )


def scrap_cost_report(
    store: Store,
    rate_card_code: str,
    since: str | None = None,
    until: str | None = None,
    group_by: str = "reason",
) -> dict[str, Any]:
    """Scrap quantity, mass and material/energy/labour cost in cents,
    grouped by reason, alloy or month. Labour is priced from the named
    rate card; material and energy come from each lot's heat."""
    if group_by not in ("reason", "alloy", "period"):
        raise ValidationError("group scrap cost by reason, alloy or period")
    card = rate_cards.get_rate_card(store, rate_card_code)
    labour_cents_per_minute = int(card["labour_cents_per_minute"])
    params = energy.period_params(since, until)
    key = {
        "reason": "e.reason_code",
        "alloy": "a.code",
        "period": "strftime('%Y-%m', e.created_at)",
    }[group_by]
    rows = store.rows(
        f"SELECT {key} AS bucket, SUM(e.quantity) AS castings, "
        "SUM(e.quantity * o.casting_weight_g) AS scrap_g, "
        "SUM(e.quantity * o.casting_weight_g * COALESCE(heat_cost.cost_mc_per_g, 0)) "
        "  AS material_mc, "
        "SUM(e.quantity * o.casting_weight_g * COALESCE(heat_energy.mc_per_g, 0)) "
        "  AS energy_mc, "
        "SUM(COALESCE(route.minutes, 0) * e.quantity "
        "    / NULLIF(l.quantity_good + l.quantity_scrap, 0)) AS absorbed_minutes "
        "FROM scrap_events e JOIN lots l ON l.id = e.lot_id "
        "JOIN orders o ON o.id = l.order_id JOIN alloys a ON a.id = o.alloy_id "
        "LEFT JOIN (SELECT heat_id, SUM(mass_g * cost_cents_per_kg) "
        "           / NULLIF(SUM(mass_g), 0) AS cost_mc_per_g "
        "           FROM charge_lines GROUP BY heat_id) heat_cost "
        "  ON heat_cost.heat_id = l.heat_id "
        "LEFT JOIN (SELECT heat_id, SUM(milli_kwh * price_cents_per_kwh) "
        "           / NULLIF((SELECT SUM(mass_g) FROM charge_lines c "
        "                     WHERE c.heat_id = energy_entries.heat_id), 0) AS mc_per_g "
        "           FROM energy_entries WHERE source_kind = 'heat' "
        "           GROUP BY heat_id) heat_energy ON heat_energy.heat_id = l.heat_id "
        "LEFT JOIN (SELECT lot_id, SUM(duration_minutes) AS minutes FROM route_steps "
        "           WHERE status = 'completed' GROUP BY lot_id) route "
        "  ON route.lot_id = l.id "
        "WHERE (? IS NULL OR e.created_at >= ?) AND (? IS NULL OR e.created_at < ?) "
        f"GROUP BY {key} ORDER BY bucket",
        params,
    )
    for row in rows:
        row["material_cents"] = int(row.pop("material_mc") or 0) // 1000
        row["energy_cents"] = int(row.pop("energy_mc") or 0) // 1000
        row["labour_cents"] = int(row["absorbed_minutes"] or 0) * labour_cents_per_minute
        row["total_cents"] = row["material_cents"] + row["energy_cents"] + row["labour_cents"]
    return {
        "group_by": group_by,
        "rate_card_code": card["code"],
        "rows": rows,
        "total_cents": sum(row["total_cents"] for row in rows),
        "castings": sum(int(row["castings"]) for row in rows),
    }


def rework_report(
    store: Store,
    rate_card_code: str,
    since: str | None = None,
    until: str | None = None,
) -> dict[str, Any]:
    """Rework attempts, minutes and labour cost by step and reason."""
    card = rate_cards.get_rate_card(store, rate_card_code)
    params = energy.period_params(since, until)
    rows = store.rows(
        "SELECT step, COALESCE(reason_code, 'unspecified') AS reason_code, "
        "COUNT(*) AS attempts, SUM(COALESCE(duration_minutes, 0)) AS minutes, "
        "COUNT(DISTINCT lot_id) AS lots "
        "FROM route_steps WHERE attempt > 1 "
        "AND (? IS NULL OR started_at >= ?) AND (? IS NULL OR started_at < ?) "
        "GROUP BY step, reason_code ORDER BY minutes DESC, step",
        params,
    )
    for row in rows:
        row["labour_cents"] = int(row["minutes"]) * int(card["labour_cents_per_minute"])
    return {
        "rate_card_code": card["code"],
        "rows": rows,
        "attempts": sum(int(row["attempts"]) for row in rows),
        "minutes": sum(int(row["minutes"]) for row in rows),
        "labour_cents": sum(row["labour_cents"] for row in rows),
    }


def first_pass_yield(store: Store) -> dict[str, Any]:
    """Monthly first-pass yield: lots completed with no rework attempt and
    no scrap, over all lots completed that month."""
    rows = store.rows(
        "SELECT strftime('%Y-%m', l.created_at) AS period, COUNT(*) AS lots, "
        "SUM(CASE WHEN l.quantity_scrap = 0 AND NOT EXISTS "
        "    (SELECT 1 FROM route_steps rs WHERE rs.lot_id = l.id AND rs.attempt > 1) "
        "  THEN 1 ELSE 0 END) AS first_pass, "
        "SUM(l.quantity_good) AS good_castings, SUM(l.quantity_scrap) AS scrap_castings "
        "FROM lots l WHERE l.status = 'completed' GROUP BY period ORDER BY period"
    )
    for row in rows:
        row["first_pass_bp"] = int(row["first_pass"]) * 10_000 // int(row["lots"])
    return {"periods": rows}
