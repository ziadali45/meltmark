"""Order fulfilment tracking: ordered vs produced vs accepted vs shipped.

Produced counts every good casting shaken out for the order; accepted
counts good castings on route-complete lots with an accepted inspection
and no open nonconformance (the shippable pool); shipped counts live
shipment lines. The backorder report is the same arithmetic restricted
to orders still owed castings, oldest due date first."""

from datetime import date
from typing import Any

from meltmark.store import Store
from meltmark.units import parse_date

_FULFILMENT_SQL = """
SELECT o.code AS order_code, c.code AS customer_code, o.part_number,
       o.status, o.due_date, o.quantity AS ordered,
       COALESCE((SELECT SUM(l.quantity_good + l.quantity_scrap) FROM lots l
                 WHERE l.order_id = o.id), 0) AS produced,
       COALESCE((SELECT SUM(l.quantity_scrap) FROM lots l
                 WHERE l.order_id = o.id), 0) AS scrapped,
       COALESCE((SELECT SUM(l.quantity_good) FROM lots l
                 WHERE l.order_id = o.id AND l.status = 'completed'
                   AND EXISTS (SELECT 1 FROM inspections i
                               WHERE i.lot_id = l.id AND i.status = 'accepted')
                   AND NOT EXISTS (SELECT 1 FROM nonconformances n
                                   WHERE n.lot_id = l.id AND n.status = 'open')), 0)
           AS accepted,
       COALESCE((SELECT SUM(sl.quantity) FROM shipment_lines sl
                 JOIN shipments s ON s.id = sl.shipment_id
                 WHERE sl.order_id = o.id AND s.status != 'cancelled'), 0) AS shipped
FROM orders o JOIN customers c ON c.id = o.customer_id
"""


def _decorate_fulfilment(row: dict[str, Any], today: date) -> dict[str, Any]:
    row["outstanding"] = int(row["ordered"]) - int(row["shipped"])
    row["ready_unshipped"] = int(row["accepted"]) - int(row["shipped"])
    row["fulfilled_bp"] = (
        int(row["shipped"]) * 10_000 // int(row["ordered"]) if row["ordered"] else 0
    )
    due = parse_date(row["due_date"], "due date") if row["due_date"] else None
    row["overdue"] = bool(due and due < today and row["outstanding"] > 0)
    row["days_overdue"] = (today - due).days if row["overdue"] and due else 0
    return row


def fulfilment_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    today = parse_date(as_of, "as of") if as_of else date.today()
    rows = store.rows(_FULFILMENT_SQL + "ORDER BY o.code")
    return {
        "as_of": today.isoformat(),
        "orders": [_decorate_fulfilment(row, today) for row in rows],
    }


def backorder_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Orders still owed castings, excluding draft/cancelled/completed,
    most overdue first so the shop floor sees the worst promise first."""
    today = parse_date(as_of, "as of") if as_of else date.today()
    rows = store.rows(
        _FULFILMENT_SQL + "WHERE o.status IN ('confirmed', 'in_production') "
        "ORDER BY o.due_date IS NULL, o.due_date, o.code"
    )
    owed = [
        _decorate_fulfilment(row, today)
        for row in rows
        if int(row["ordered"]) - int(row["shipped"]) > 0
    ]
    return {
        "as_of": today.isoformat(),
        "backorders": owed,
        "orders_owed": len(owed),
        "castings_owed": sum(int(row["outstanding"]) for row in owed),
        "overdue_orders": sum(1 for row in owed if row["overdue"]),
    }
