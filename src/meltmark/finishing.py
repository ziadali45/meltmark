"""Finishing queue: where lots wait, how long, and which step is
the bottleneck.

A lot's current step is its lowest-sequence step not yet completed
or reworked. Queue depth is lots waiting at each step; ageing is
days since the lot entered the route. Step durations come from
completed steps' recorded minutes, so the bottleneck claim rests on
measured work, not opinion.
"""

from typing import Any

from meltmark import specs
from meltmark.store import Store
from meltmark.units import as_of_date, parse_date


def _percentile(values: list[int], pct: int) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, (len(ordered) * pct + 99) // 100 - 1)
    return ordered[max(0, index)]


def finishing_queue(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Lots in route grouped by current step, oldest first."""
    day = as_of_date(as_of)
    lots = store.rows(
        "SELECT l.code AS lot_code, l.quantity_good, l.created_at, "
        "o.code AS order_code, o.due_date "
        "FROM lots l JOIN orders o ON o.id = l.order_id "
        "WHERE l.status = 'in_route' ORDER BY l.created_at, l.code"
    )
    steps = store.rows(
        "SELECT l.code AS lot_code, s.step, s.sequence, s.attempt, s.status "
        "FROM route_steps s JOIN lots l ON l.id = s.lot_id "
        "WHERE l.status = 'in_route' ORDER BY l.code, s.sequence, s.attempt"
    )
    current: dict[str, dict[str, Any]] = {}
    attempts: dict[str, int] = {}
    for step in steps:
        attempts[str(step["lot_code"])] = max(
            attempts.get(str(step["lot_code"]), 1), int(step["attempt"])
        )
        if step["status"] in ("pending", "in_progress") and step["lot_code"] not in current:
            current[str(step["lot_code"])] = step
    queue: dict[str, list[dict[str, Any]]] = {step: [] for step in specs.ROUTE_STEPS}
    unrouted: list[str] = []
    for lot in lots:
        current_step = current.get(str(lot["lot_code"]))
        if current_step is None:
            unrouted.append(str(lot["lot_code"]))
            continue
        entered = parse_date(str(lot["created_at"])[:10], "lot created")
        queue[str(current_step["step"])].append(
            {
                "lot_code": lot["lot_code"],
                "order_code": lot["order_code"],
                "due_date": lot["due_date"],
                "quantity_good": lot["quantity_good"],
                "step_status": current_step["status"],
                "attempt": current_step["attempt"],
                "age_days": (day - entered).days,
            }
        )
    durations = store.rows(
        "SELECT step, duration_minutes FROM route_steps "
        "WHERE status = 'completed' AND duration_minutes IS NOT NULL"
    )
    by_step: dict[str, list[int]] = {}
    for row in durations:
        by_step.setdefault(str(row["step"]), []).append(int(row["duration_minutes"]))
    step_rows: list[dict[str, Any]] = []
    for step_name in specs.ROUTE_STEPS:
        waiting = queue[step_name]
        minutes = by_step.get(step_name, [])
        step_rows.append(
            {
                "step": step_name,
                "lots_waiting": len(waiting),
                "castings_waiting": sum(int(lot["quantity_good"]) for lot in waiting),
                "oldest_age_days": max((int(lot["age_days"]) for lot in waiting), default=None),
                "completed_steps": len(minutes),
                "avg_duration_minutes": sum(minutes) // len(minutes) if minutes else None,
                "p90_duration_minutes": _percentile(minutes, 90),
                "lots": waiting,
            }
        )
    bottleneck = max(step_rows, key=lambda row: int(row["lots_waiting"]), default=None)
    return {
        "as_of": day.isoformat(),
        "lots_in_route": len(lots),
        "unrouted_lots": unrouted,
        "reworked_lots": sorted(code for code, count in attempts.items() if count > 1),
        "steps": step_rows,
        "bottleneck_step": (
            bottleneck["step"] if bottleneck and bottleneck["lots_waiting"] else None
        ),
    }
