"""Shipment analytics: dispatched weight and packing
overhead by customer and carrier, and shipments stuck
between dispatch and delivery.

Packing weight is freight paid for cardboard and timber.
Tracking it as a share of shipped weight per customer shows
where packing practice, not casting weight, drives the
freight bill."""

from typing import Any

from meltmark.store import Store
from meltmark.units import as_of_date, parse_date


def shipment_rows(store: Store) -> list[dict[str, Any]]:
    """Every shipment with line quantity and weights."""
    return store.rows(
        "SELECT s.code, c.code AS customer_code, s.status, s.carrier, "
        "s.dispatched_at, s.delivered_at, "
        "COALESCE(SUM(l.quantity), 0) AS quantity, "
        "COALESCE(SUM(l.quantity * l.unit_weight_g), 0) AS net_g, "
        "COALESCE(SUM(l.packing_g), 0) AS packing_g "
        "FROM shipments s JOIN customers c ON c.id = s.customer_id "
        "LEFT JOIN shipment_lines l ON l.shipment_id = s.id "
        "GROUP BY s.id ORDER BY s.created_at, s.code"
    )


def _packing_bp(row: dict[str, Any]) -> int:
    net = int(row["net_g"])
    return int(row["packing_g"]) * 10_000 // net if net else 0


def customer_profiles(store: Store) -> list[dict[str, Any]]:
    """Shipped quantity, net and packing weight per
    customer, heaviest packing share first."""
    by_customer: dict[str, list[dict[str, Any]]] = {}
    for row in shipment_rows(store):
        by_customer.setdefault(str(row["customer_code"]), []).append(row)
    profiles: list[dict[str, Any]] = []
    for customer, rows in by_customer.items():
        net = sum(int(row["net_g"]) for row in rows)
        packing = sum(int(row["packing_g"]) for row in rows)
        profiles.append(
            {
                "customer_code": customer,
                "shipments": len(rows),
                "quantity": sum(int(row["quantity"]) for row in rows),
                "net_g": net,
                "packing_g": packing,
                "packing_bp": packing * 10_000 // net if net else 0,
            }
        )
    profiles.sort(key=lambda p: (-int(p["packing_bp"]), str(p["customer_code"])))
    return profiles


def carrier_profiles(store: Store) -> list[dict[str, Any]]:
    """Shipments and gross weight per carrier; a blank
    carrier is named unrecorded, not dropped."""
    by_carrier: dict[str, list[dict[str, Any]]] = {}
    for row in shipment_rows(store):
        by_carrier.setdefault(str(row["carrier"]) or "unrecorded", []).append(row)
    profiles: list[dict[str, Any]] = []
    for carrier, rows in by_carrier.items():
        profiles.append(
            {
                "carrier": carrier,
                "shipments": len(rows),
                "quantity": sum(int(row["quantity"]) for row in rows),
                "gross_g": sum(int(row["net_g"]) + int(row["packing_g"]) for row in rows),
                "delivered": sum(1 for row in rows if row["delivered_at"]),
            }
        )
    profiles.sort(key=lambda p: (-int(p["gross_g"]), str(p["carrier"])))
    return profiles


def in_transit(store: Store, as_of: str | None = None) -> list[dict[str, Any]]:
    """Dispatched but undelivered shipments with days in
    transit at the as-of date, longest first."""
    day = as_of_date(as_of)
    rows = [row for row in shipment_rows(store) if row["dispatched_at"] and not row["delivered_at"]]
    result = [
        {
            "code": row["code"],
            "customer_code": row["customer_code"],
            "carrier": row["carrier"],
            "dispatched_at": row["dispatched_at"],
            "days_in_transit": (
                day - parse_date(str(row["dispatched_at"])[:10], "dispatched at")
            ).days,
            "packing_bp": _packing_bp(row),
        }
        for row in rows
    ]
    result.sort(key=lambda r: (-int(r["days_in_transit"]), str(r["code"])))
    return result


def report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Dispatch picture: shipments, gross weight, overall
    packing share, and shipments still in transit."""
    rows = shipment_rows(store)
    net = sum(int(row["net_g"]) for row in rows)
    packing = sum(int(row["packing_g"]) for row in rows)
    transit = in_transit(store, as_of)
    return {
        "as_of": as_of_date(as_of).isoformat(),
        "shipments": len(rows),
        "quantity": sum(int(row["quantity"]) for row in rows),
        "net_g": net,
        "packing_g": packing,
        "gross_g": net + packing,
        "packing_bp": packing * 10_000 // net if net else 0,
        "in_transit": [row["code"] for row in transit],
        "customers": customer_profiles(store),
        "carriers": carrier_profiles(store),
    }
