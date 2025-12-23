"""Supplier lead-time analytics: how long purchase orders
actually take, how variable that is, and what safety stock
the variability implies.

Lead time runs from order placement to the receipt that
completes the order. On-time is judged against the expected
date recorded at placement. Variability is the coefficient
of variation of lead days; the safety-stock suggestion uses
the classic z-sigma form against average daily demand so a
planner can price the buffer a supplier's unreliability
forces the foundry to carry."""

from datetime import date
from typing import Any

from meltmark.store import Store
from meltmark.units import parse_date


def _day(text: str) -> date:
    return parse_date(text[:10], "timestamp date")


def order_outcomes(store: Store) -> list[dict[str, Any]]:
    """Every placed purchase order with its receipt span:
    first and last receipt, fill share and on-time verdict."""
    rows = store.rows(
        "SELECT po.code, s.code AS supplier_code, po.ordered_at, po.expected_at, "
        "po.status, SUM(l.quantity_g) AS ordered_g, SUM(l.received_g) AS received_g, "
        "MIN(r.received_at) AS first_receipt, MAX(r.received_at) AS last_receipt "
        "FROM purchase_orders po "
        "JOIN suppliers s ON s.id = po.supplier_id "
        "JOIN po_lines l ON l.po_id = po.id "
        "LEFT JOIN goods_receipts r ON r.po_line_id = l.id "
        "WHERE po.ordered_at IS NOT NULL "
        "GROUP BY po.id ORDER BY po.ordered_at, po.code"
    )
    outcomes = []
    for row in rows:
        ordered = _day(str(row["ordered_at"]))
        complete = int(row["received_g"]) >= int(row["ordered_g"]) and row["last_receipt"]
        lead_days = (_day(str(row["last_receipt"])) - ordered).days if complete else None
        expected = _day(str(row["expected_at"])) if row["expected_at"] else None
        outcomes.append(
            {
                "code": row["code"],
                "supplier_code": row["supplier_code"],
                "status": row["status"],
                "ordered_g": int(row["ordered_g"]),
                "received_g": int(row["received_g"]),
                "fill_bp": int(row["received_g"]) * 10_000 // int(row["ordered_g"])
                if int(row["ordered_g"])
                else None,
                "complete": bool(complete),
                "lead_days": lead_days,
                "on_time": (
                    _day(str(row["last_receipt"])) <= expected
                    if complete and expected is not None
                    else None
                ),
            }
        )
    return outcomes


def lead_statistics(lead_days: list[int]) -> dict[str, Any]:
    """Mean, spread and variability of observed lead days."""
    if not lead_days:
        return {"orders": 0, "mean_milli_days": None, "variability_bp": None, "max_days": None}
    mean_milli = sum(lead_days) * 1000 // len(lead_days)
    variance = sum((days * 1000 - mean_milli) ** 2 for days in lead_days) // len(lead_days)
    deviation_milli = int(variance**0.5)
    return {
        "orders": len(lead_days),
        "mean_milli_days": mean_milli,
        "deviation_milli_days": deviation_milli,
        "variability_bp": deviation_milli * 10_000 // mean_milli if mean_milli else None,
        "max_days": max(lead_days),
        "min_days": min(lead_days),
    }


def safety_stock_g(daily_demand_g: int, deviation_milli_days: int, z_milli: int = 1645) -> int:
    """Buffer against lead-time variability at the given
    service factor (z 1.645 is roughly 95 percent): daily
    demand times z times lead deviation, all integer."""
    return daily_demand_g * z_milli * deviation_milli_days // 1_000_000
