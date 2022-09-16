"""Due-date risk: will open orders finish their route in time?

Remaining work is the longest chain of unfinished route steps among an
order's lots (lots run in parallel, steps do not), or the full route
plus a melt lead when nothing has been cast yet. At a configurable
steps-per-day pace that gives a projected finish date; orders are
bucketed overdue, at risk (projected after due), or on track."""

from datetime import date, timedelta
from typing import Any

from meltmark import specs
from meltmark.errors import ValidationError
from meltmark.store import Store
from meltmark.units import parse_date, require_positive


def due_date_risk(
    store: Store,
    as_of: str | None = None,
    steps_per_day: int = 1,
    melt_lead_days: int = 2,
) -> dict[str, Any]:
    require_positive(steps_per_day, "steps per day")
    if melt_lead_days < 0:
        raise ValidationError("melt lead days must not be negative")
    today = parse_date(as_of, "as of") if as_of else date.today()
    rows = store.rows(
        "SELECT o.code AS order_code, c.code AS customer_code, o.part_number, "
        "o.status, o.due_date, o.quantity, "
        "COUNT(DISTINCT l.id) AS lots, "
        "COALESCE(SUM(l.quantity_good), 0) AS good_castings, "
        "COALESCE((SELECT SUM(sl.quantity) FROM shipment_lines sl "
        "          JOIN shipments s ON s.id = sl.shipment_id "
        "          WHERE sl.order_id = o.id AND s.status != 'cancelled'), 0) AS shipped "
        "FROM orders o JOIN customers c ON c.id = o.customer_id "
        "LEFT JOIN lots l ON l.order_id = o.id "
        "WHERE o.status IN ('confirmed', 'in_production') "
        "GROUP BY o.id ORDER BY o.due_date IS NULL, o.due_date, o.code"
    )
    remaining = _remaining_steps(store)
    assessed = []
    for row in rows:
        outstanding = int(row["quantity"]) - int(row["shipped"])
        if outstanding <= 0:
            continue
        steps_left = remaining.get(row["order_code"])
        if steps_left is None:
            # Nothing cast yet: melt lead plus the whole finishing route.
            projected_days = melt_lead_days + _ceil_div(len(specs.ROUTE_STEPS), steps_per_day)
            steps_left = len(specs.ROUTE_STEPS)
        else:
            projected_days = _ceil_div(steps_left, steps_per_day)
        projected = today + timedelta(days=projected_days)
        due = parse_date(row["due_date"], "due date") if row["due_date"] else None
        if due is None:
            risk = "no_due_date"
        elif due < today:
            risk = "overdue"
        elif projected > due:
            risk = "at_risk"
        else:
            risk = "on_track"
        assessed.append(
            {
                **row,
                "outstanding": outstanding,
                "remaining_steps": steps_left,
                "projected_finish": projected.isoformat(),
                "days_to_due": (due - today).days if due else None,
                "risk": risk,
            }
        )
    order = {"overdue": 0, "at_risk": 1, "no_due_date": 2, "on_track": 3}
    assessed.sort(
        key=lambda row: (order[row["risk"]], row["due_date"] or "9999", row["order_code"])
    )
    return {
        "as_of": today.isoformat(),
        "steps_per_day": steps_per_day,
        "orders": assessed,
        "overdue": sum(1 for row in assessed if row["risk"] == "overdue"),
        "at_risk": sum(1 for row in assessed if row["risk"] == "at_risk"),
    }


def _ceil_div(value: int, divisor: int) -> int:
    return -(-value // divisor)


def _remaining_steps(store: Store) -> dict[str, int]:
    """Longest unfinished step chain per order, latest attempts only."""
    rows = store.rows(
        "SELECT o.code AS order_code, rs.lot_id, COUNT(*) AS steps_left "
        "FROM route_steps rs JOIN lots l ON l.id = rs.lot_id "
        "JOIN orders o ON o.id = l.order_id "
        "WHERE l.status = 'in_route' AND rs.status IN ('pending', 'in_progress') "
        "AND rs.attempt = (SELECT MAX(attempt) FROM route_steps "
        "                  WHERE lot_id = rs.lot_id AND step = rs.step) "
        "GROUP BY o.code, rs.lot_id"
    )
    longest: dict[str, int] = {}
    for row in rows:
        code = row["order_code"]
        longest[code] = max(longest.get(code, 0), int(row["steps_left"]))
    return longest
