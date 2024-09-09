"""Supplier delivery adherence: promised dates against receipts.

Each purchase order line with a delivery date is judged by its
first goods receipt: on time, late by days, or still outstanding
past the promised date. Suppliers are ranked by on-time share so
purchasing sees reliability, not just price.
"""

from typing import Any

from meltmark.store import Store
from meltmark.units import as_of_date, parse_date


def supplier_delivery(store: Store, as_of: str | None = None) -> dict[str, Any]:
    day = as_of_date(as_of)
    rows = store.rows(
        "SELECT s.code AS supplier_code, po.code AS po_code, "
        "pl.line_no, pl.delivery_date, pl.quantity_g, pl.received_g, "
        "(SELECT MIN(gr.received_at) FROM goods_receipts gr "
        "WHERE gr.po_line_id = pl.id) AS first_received_at "
        "FROM po_lines pl "
        "JOIN purchase_orders po ON po.id = pl.po_id "
        "JOIN suppliers s ON s.id = po.supplier_id "
        "WHERE pl.delivery_date IS NOT NULL "
        "ORDER BY s.code, pl.delivery_date, po.code, pl.line_no"
    )
    suppliers: dict[str, dict[str, Any]] = {}
    late_lines = []
    overdue_lines = []
    for row in rows:
        promised = parse_date(row["delivery_date"], "delivery date")
        entry = suppliers.setdefault(
            str(row["supplier_code"]),
            {
                "supplier_code": row["supplier_code"],
                "lines": 0,
                "on_time": 0,
                "late": 0,
                "overdue_outstanding": 0,
                "total_late_days": 0,
            },
        )
        entry["lines"] += 1
        if row["first_received_at"]:
            received = parse_date(str(row["first_received_at"])[:10], "received at")
            late_days = (received - promised).days
            if late_days > 0:
                entry["late"] += 1
                entry["total_late_days"] += late_days
                late_lines.append({**row, "late_days": late_days})
            else:
                entry["on_time"] += 1
        elif promised < day:
            entry["overdue_outstanding"] += 1
            overdue_lines.append({**row, "overdue_days": (day - promised).days})
    ranked = []
    for entry in suppliers.values():
        judged = entry["on_time"] + entry["late"]
        entry["on_time_bp"] = entry["on_time"] * 10_000 // judged if judged else None
        ranked.append(entry)
    ranked.sort(key=lambda entry: (entry["on_time_bp"] is None, entry["on_time_bp"]))
    return {
        "as_of": day.isoformat(),
        "suppliers": ranked,
        "late_lines": late_lines,
        "overdue_lines": overdue_lines,
    }
