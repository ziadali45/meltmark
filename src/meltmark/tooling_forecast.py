"""Tooling life forecast: usage rate, projected exhaustion, overdue
inspections and repair burden. Rates use recorded usage only, because
mold cavities carry no date; the basis is stated on every result so a
projection is never mistaken for a measurement. Dates are explicit
inputs, never the wall clock, so forecasts are reproducible.
"""

from datetime import date, timedelta
from typing import Any

from meltmark import tooling
from meltmark.errors import ValidationError
from meltmark.store import Store
from meltmark.units import as_of_date, parse_date

# One aggregate row per tool: declared life, recorded usage span and
# poured mold cavities, so a fleet forecast is a single query.
_SELECT = (
    "SELECT t.code AS tooling_code, t.status, p.expected_castings, "
    "COALESCE(u.recorded, 0) AS recorded_castings, u.first_used_on, u.last_used_on, "
    "COALESCE(u.recorded, 0) + COALESCE(m.mold_castings, 0) AS castings_made "
    "FROM tooling t LEFT JOIN tooling_profiles p ON p.tooling_id = t.id "
    "LEFT JOIN (SELECT tooling_id, MIN(used_on) AS first_used_on, "
    "MAX(used_on) AS last_used_on, SUM(castings) AS recorded "
    "FROM tooling_usage GROUP BY tooling_id) u ON u.tooling_id = t.id "
    "LEFT JOIN (SELECT pattern_id, SUM(cavities) AS mold_castings FROM molds "
    "WHERE status IN ('poured', 'shakeout', 'closed') GROUP BY pattern_id) m "
    "ON m.pattern_id = t.id"
)


def forecast(store: Store, tooling_code: str, as_of: str) -> dict[str, Any]:
    """Project when a tool reaches its expected castings at its recorded
    usage rate: castings per day over the span from first recorded usage
    to the as-of date, exact in milli-castings with ceiling days."""
    day = as_of_date(as_of)
    existing = tooling.get_tooling(store, tooling_code)
    row = store.one(_SELECT + " WHERE t.id = ?", (existing["id"],))
    if row is None:  # pragma: no cover - get_tooling already proved the row
        raise ValidationError(f"tooling not found: {tooling_code}")
    return _project(row, day)


def _project(row: dict[str, Any], day: date) -> dict[str, Any]:
    expected = row["expected_castings"]
    result: dict[str, Any] = {
        "tooling_code": row["tooling_code"],
        "status": row["status"],
        "as_of": day.isoformat(),
        "expected_castings": expected,
        "castings_made": row["castings_made"],
        "recorded_castings": row["recorded_castings"],
        "first_used_on": row["first_used_on"],
        "last_used_on": row["last_used_on"],
        "rate_basis": "recorded usage only; mold cavities carry no date",
    }
    if not expected:
        result["forecast"] = "no expected castings declared"
        return result
    remaining = int(expected) - int(row["castings_made"])
    result["life_remaining_castings"] = remaining
    result["life_used_bp"] = int(row["castings_made"]) * 10_000 // int(expected)
    if remaining <= 0:
        result["forecast"] = "expected life reached"
        result["projected_exhaustion_on"] = None
        return result
    if not row["first_used_on"] or not row["recorded_castings"]:
        result["forecast"] = "no recorded usage to rate"
        result["projected_exhaustion_on"] = None
        return result
    first = parse_date(str(row["first_used_on"]), "first used on")
    span_days = max((day - first).days, 1)
    rate_milli = int(row["recorded_castings"]) * 1000 // span_days
    result["span_days"] = span_days
    result["castings_per_day_milli"] = rate_milli
    if rate_milli == 0:
        result["forecast"] = "recorded rate rounds to zero"
        result["projected_exhaustion_on"] = None
        return result
    days_left = -(-remaining * 1000 // rate_milli)
    result["days_to_exhaustion"] = days_left
    result["projected_exhaustion_on"] = (day + timedelta(days=days_left)).isoformat()
    result["forecast"] = "projected at recorded rate"
    return result


def fleet_forecast(store: Store, as_of: str, within_days: int = 180) -> dict[str, Any]:
    """Every non-retired tool with a declared life, soonest projected
    exhaustion first; tools without a rate sort last, stated as such.
    The horizon flags which tools need a replacement decision soon."""
    if within_days < 0:
        raise ValidationError(f"within days must not be negative, got {within_days}")
    day = as_of_date(as_of)
    rows = store.rows(
        _SELECT + " WHERE t.status != 'retired' AND p.expected_castings IS NOT NULL ORDER BY t.code"
    )
    tools = [_project(row, day) for row in rows]
    for tool in tools:
        days = tool.get("days_to_exhaustion")
        tool["decision_due"] = days is not None and int(days) <= within_days
    tools.sort(
        key=lambda tool: (
            tool.get("projected_exhaustion_on") is None,
            str(tool.get("projected_exhaustion_on") or ""),
            str(tool["tooling_code"]),
        )
    )
    return {
        "as_of": day.isoformat(),
        "within_days": within_days,
        "tools": tools,
        "decision_due_count": sum(1 for tool in tools if tool["decision_due"]),
    }


def overdue_inspections(store: Store, as_of: str) -> dict[str, Any]:
    """Tools whose latest inspection promised a next date now past, plus
    tools never inspected. A retired tool owes no inspection."""
    day = as_of_date(as_of)
    rows = store.rows(
        "SELECT t.code AS tooling_code, t.status, "
        "(SELECT MAX(i.inspected_on) FROM tooling_inspections i "
        "WHERE i.tooling_id = t.id) AS last_inspected_on, "
        "(SELECT i.next_due_on FROM tooling_inspections i "
        "WHERE i.tooling_id = t.id ORDER BY i.inspected_on DESC, i.id DESC "
        "LIMIT 1) AS next_due_on FROM tooling t "
        "WHERE t.status != 'retired' ORDER BY t.code"
    )
    overdue: list[dict[str, Any]] = []
    for row in rows:
        due = row["next_due_on"]
        if row["last_inspected_on"] is None:
            overdue.append({**row, "reason": "never inspected", "days_overdue": None})
        elif due and parse_date(str(due), "next due on") < day:
            overdue.append(
                {
                    **row,
                    "reason": "next inspection date passed",
                    "days_overdue": (day - parse_date(str(due), "next due on")).days,
                }
            )
    return {"as_of": day.isoformat(), "overdue": overdue, "overdue_count": len(overdue)}


def repair_burden(store: Store) -> dict[str, Any]:
    """Completed repair spend against purchase price per tool, worst
    burden first: a tool whose repairs pass its purchase price is a
    replacement candidate, stated in basis points of purchase."""
    rows = store.rows(
        "SELECT t.code AS tooling_code, t.status, "
        "COALESCE(p.purchase_cost_cents, 0) AS purchase_cost_cents, "
        "COALESCE((SELECT SUM(r.cost_cents) FROM tooling_repairs r "
        "WHERE r.tooling_id = t.id AND r.status = 'completed'), 0) "
        "AS repair_cost_cents, "
        "(SELECT COUNT(*) FROM tooling_repairs r WHERE r.tooling_id = t.id "
        "AND r.status = 'completed') AS completed_repairs "
        "FROM tooling t LEFT JOIN tooling_profiles p ON p.tooling_id = t.id "
        "ORDER BY t.code"
    )
    for row in rows:
        purchase = int(row["purchase_cost_cents"])
        repairs = int(row["repair_cost_cents"])
        row["repair_burden_bp"] = repairs * 10_000 // purchase if purchase else None
        row["repairs_exceed_purchase"] = purchase > 0 and repairs > purchase
    rows.sort(key=lambda row: (-(row["repair_burden_bp"] or -1), str(row["tooling_code"])))
    return {
        "tools": rows,
        "exceeding_count": sum(1 for row in rows if row["repairs_exceed_purchase"]),
    }
