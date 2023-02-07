"""Tooling life forecast: usage rate, projected exhaustion, overdue
inspections and repair burden. Rates use recorded usage only, because
mold cavities carry no date; the basis is stated on every result so a
projection is never mistaken for a measurement. Dates are explicit
inputs, never the wall clock, so forecasts are reproducible.
"""

from datetime import timedelta
from typing import Any

from meltmark import pattern_shop, tooling_life
from meltmark.errors import ValidationError
from meltmark.store import Store
from meltmark.units import parse_date


def forecast(store: Store, tooling_code: str, as_of: str) -> dict[str, Any]:
    """Project when a tool reaches its expected castings at its recorded
    usage rate: castings per day over the span from first recorded usage
    to the as-of date, exact in milli-castings with ceiling days."""
    day = parse_date(as_of, "as of")
    profiled = pattern_shop.tool_profile(store, tooling_code)
    profile = profiled["profile"] or {}
    expected = profile.get("expected_castings")
    usage = tooling_life.usage_summary(store, tooling_code)
    span = store.aggregate(
        "SELECT MIN(used_on) AS first_used_on, MAX(used_on) AS last_used_on, "
        "COALESCE(SUM(castings), 0) AS recorded FROM tooling_usage "
        "WHERE tooling_id = ?",
        (profiled["id"],),
    )
    result: dict[str, Any] = {
        "tooling_code": profiled["code"],
        "status": profiled["status"],
        "as_of": day.isoformat(),
        "expected_castings": expected,
        "castings_made": usage["total_castings"],
        "recorded_castings": span["recorded"],
        "first_used_on": span["first_used_on"],
        "last_used_on": span["last_used_on"],
        "rate_basis": "recorded usage only; mold cavities carry no date",
    }
    if not expected:
        result["forecast"] = "no expected castings declared"
        return result
    remaining = int(expected) - int(usage["total_castings"])
    result["life_remaining_castings"] = remaining
    result["life_used_bp"] = int(usage["total_castings"]) * 10_000 // int(expected)
    if remaining <= 0:
        result["forecast"] = "expected life reached"
        result["projected_exhaustion_on"] = None
        return result
    if not span["first_used_on"] or not span["recorded"]:
        result["forecast"] = "no recorded usage to rate"
        result["projected_exhaustion_on"] = None
        return result
    first = parse_date(str(span["first_used_on"]), "first used on")
    span_days = max((day - first).days, 1)
    rate_milli = int(span["recorded"]) * 1000 // span_days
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
    day = parse_date(as_of, "as of")
    rows = store.rows(
        "SELECT t.code FROM tooling t JOIN tooling_profiles p "
        "ON p.tooling_id = t.id WHERE t.status != 'retired' "
        "AND p.expected_castings IS NOT NULL ORDER BY t.code"
    )
    tools = [forecast(store, str(row["code"]), day.isoformat()) for row in rows]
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
    day = parse_date(as_of, "as of")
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
