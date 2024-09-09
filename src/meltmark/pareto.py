"""Scrap and rework Pareto analysis: which few causes carry most of
the loss, and whether they are getting better or worse.

Shares are exact basis points of the period total with a cumulative
column, so the vital few are read off the table instead of eyeballed.
The trend view compares each reason's share between the first and
second half of the window; a reason can fall in count while rising in
share, and both are reported.
"""

from typing import Any

from meltmark import energy, specs
from meltmark.errors import ValidationError
from meltmark.store import Store

_SCRAP_KEYS = {
    "reason": "e.reason_code",
    "step": "e.step",
    "alloy": "a.code",
    "part": "o.part_number",
    "customer": "c.code",
}


def _with_shares(rows: list[dict[str, Any]], value: str) -> int:
    """Annotate rows (already sorted descending) with share and
    cumulative basis points; returns the total."""
    total = sum(int(row[value]) for row in rows)
    cumulative = 0
    for row in rows:
        share = int(row[value]) * 10_000 // total if total else 0
        cumulative += share
        row["share_bp"] = share
        row["cumulative_bp"] = min(cumulative, 10_000)
        row["vital_few"] = cumulative - share < 8_000
    return total


def scrap_pareto(
    store: Store,
    group_by: str = "reason",
    since: str | None = None,
    until: str | None = None,
) -> dict[str, Any]:
    """Scrap castings and mass ranked by reason, step, alloy, part or
    customer, with share/cumulative basis points and the vital few
    (rows up to the 80% cumulative line) flagged."""
    if group_by not in _SCRAP_KEYS:
        raise ValidationError(f"group scrap pareto by {', '.join(_SCRAP_KEYS)}")
    key = _SCRAP_KEYS[group_by]
    rows = store.rows(
        f"SELECT {key} AS bucket, SUM(e.quantity) AS castings, "
        "SUM(e.quantity * o.casting_weight_g) AS scrap_g, "
        "COUNT(DISTINCT e.lot_id) AS lots "
        "FROM scrap_events e JOIN lots l ON l.id = e.lot_id "
        "JOIN orders o ON o.id = l.order_id JOIN alloys a ON a.id = o.alloy_id "
        "JOIN customers c ON c.id = o.customer_id "
        "WHERE (? IS NULL OR e.created_at >= ?) AND (? IS NULL OR e.created_at < ?) "
        f"GROUP BY {key} ORDER BY castings DESC, bucket",
        energy.period_params(since, until),
    )
    total = _with_shares(rows, "castings")
    return {
        "group_by": group_by,
        "total_castings": total,
        "total_scrap_g": sum(int(row["scrap_g"]) for row in rows),
        "vital_few": [row["bucket"] for row in rows if row["vital_few"]],
        "rows": rows,
    }


def rework_pareto(
    store: Store,
    group_by: str = "step",
    since: str | None = None,
    until: str | None = None,
) -> dict[str, Any]:
    """Rework minutes ranked by step or reason. Minutes, not attempts,
    carry the cost, so the ranking follows minutes."""
    keys = {"step": "step", "reason": "COALESCE(reason_code, 'unspecified')"}
    if group_by not in keys:
        raise ValidationError("group rework pareto by step or reason")
    key = keys[group_by]
    rows = store.rows(
        f"SELECT {key} AS bucket, COUNT(*) AS attempts, "
        "SUM(COALESCE(duration_minutes, 0)) AS minutes, "
        "COUNT(DISTINCT lot_id) AS lots "
        "FROM route_steps WHERE attempt > 1 "
        "AND (? IS NULL OR started_at >= ?) AND (? IS NULL OR started_at < ?) "
        f"GROUP BY {key} ORDER BY minutes DESC, bucket",
        energy.period_params(since, until),
    )
    total = _with_shares(rows, "minutes")
    return {
        "group_by": group_by,
        "total_minutes": total,
        "total_attempts": sum(int(row["attempts"]) for row in rows),
        "vital_few": [row["bucket"] for row in rows if row["vital_few"]],
        "rows": rows,
    }


def scrap_trend(store: Store, months: int = 6) -> dict[str, Any]:
    """Monthly scrap by reason for the most recent months with data,
    plus each reason's share change between the window halves."""
    if months < 2 or months > 24:
        raise ValidationError(f"months must be between 2 and 24, got {months}")
    rows = store.rows(
        "SELECT strftime('%Y-%m', e.created_at) AS period, e.reason_code, "
        "SUM(e.quantity) AS castings FROM scrap_events e "
        "GROUP BY period, e.reason_code ORDER BY period, castings DESC"
    )
    periods = sorted({str(row["period"]) for row in rows})[-months:]
    rows = [row for row in rows if row["period"] in periods]
    half = len(periods) // 2
    first, second = set(periods[:half]), set(periods[half:])
    totals = {
        "first": sum(int(r["castings"]) for r in rows if r["period"] in first),
        "second": sum(int(r["castings"]) for r in rows if r["period"] in second),
    }
    reasons: dict[str, dict[str, int]] = {}
    for row in rows:
        entry = reasons.setdefault(str(row["reason_code"]), {"first": 0, "second": 0})
        entry["first" if row["period"] in first else "second"] += int(row["castings"])
    movement: list[dict[str, int | str]] = []
    for reason in specs.REASON_CODES:
        counts = reasons.get(reason)
        if counts is None:
            continue
        share_first = counts["first"] * 10_000 // totals["first"] if totals["first"] else 0
        share_second = counts["second"] * 10_000 // totals["second"] if totals["second"] else 0
        movement.append(
            {
                "reason_code": reason,
                "first_half_castings": counts["first"],
                "second_half_castings": counts["second"],
                "first_half_share_bp": share_first,
                "second_half_share_bp": share_second,
                "share_change_bp": share_second - share_first,
            }
        )
    movement.sort(key=lambda row: -abs(int(row["share_change_bp"])))
    return {"periods": periods, "monthly": rows, "movement": movement}
