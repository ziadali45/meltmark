"""Supplier spend and lead-time reporting, aggregated in SQL.

Spend is valued at line prices: ordered value and received value in exact
milli-cents. Lead time is measured from the day an order was sent to each
receipt against it; on-time compares the receipt date with the line's
delivery date, falling back to the order's expected date."""

from typing import Any

from meltmark.store import Store
from meltmark.units import parse_moment


def supplier_performance(
    store: Store, since: str | None = None, until: str | None = None
) -> dict[str, Any]:
    """Per-supplier orders, spend, outstanding mass, average actual lead
    days and on-time share for receipts in [since, until)."""
    for stamp, label in ((since, "since"), (until, "until")):
        if stamp:
            parse_moment(stamp, label)
    rows = store.rows(
        "SELECT s.code AS supplier_code, s.name AS supplier_name, s.lead_time_days, "
        "COUNT(DISTINCT po.id) AS purchase_orders, "
        "COALESCE(SUM(l.quantity_g * l.unit_cost_cents_per_kg), 0) AS ordered_mc, "
        "COALESCE(SUM(l.received_g * l.unit_cost_cents_per_kg), 0) AS received_mc, "
        "COALESCE(SUM(l.quantity_g - l.received_g), 0) AS outstanding_g "
        "FROM suppliers s LEFT JOIN purchase_orders po ON po.supplier_id = s.id "
        "AND po.status != 'cancelled' LEFT JOIN po_lines l ON l.po_id = po.id "
        "GROUP BY s.id ORDER BY s.code"
    )
    lead = {
        row["supplier_code"]: row
        for row in store.rows(
            "SELECT s.code AS supplier_code, COUNT(g.id) AS receipts, "
            "AVG(julianday(g.received_at) - julianday(po.ordered_at)) AS avg_lead_days, "
            "SUM(CASE WHEN date(g.received_at) <= COALESCE(l.delivery_date, po.expected_at) "
            "THEN 1 ELSE 0 END) AS on_time, "
            "SUM(CASE WHEN COALESCE(l.delivery_date, po.expected_at) IS NOT NULL "
            "THEN 1 ELSE 0 END) AS dated_receipts "
            "FROM goods_receipts g JOIN po_lines l ON l.id = g.po_line_id "
            "JOIN purchase_orders po ON po.id = l.po_id "
            "JOIN suppliers s ON s.id = po.supplier_id "
            "WHERE (? IS NULL OR g.received_at >= ?) AND (? IS NULL OR g.received_at < ?) "
            "GROUP BY s.code",
            (since, since, until, until),
        )
    }
    for row in rows:
        for field in ("ordered", "received"):
            milli = int(row.pop(f"{field}_mc"))
            row[f"{field}_value_cents"] = milli // 1000
            row[f"{field}_value_remainder_milli_cents"] = milli % 1000
        stats = lead.get(row["supplier_code"])
        row["receipts"] = int(stats["receipts"]) if stats else 0
        average = stats["avg_lead_days"] if stats else None
        row["avg_lead_days_x100"] = round(float(average) * 100) if average is not None else None
        dated = int(stats["dated_receipts"]) if stats else 0
        on_time = int(stats["on_time"]) if stats and stats["on_time"] is not None else 0
        row["on_time_bp"] = on_time * 10_000 // dated if dated else None
    return {"since": since, "until": until, "suppliers": rows}
