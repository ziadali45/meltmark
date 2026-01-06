"""Shipment transit analytics: how long castings spend on
the road, which carriers keep their pace, and which
dispatched loads have been out too long.

Transit time is measured from dispatch to delivery in
whole days. A carrier profile needs delivered shipments;
dispatched-but-undelivered loads are aged against the
carrier's own median so a slow lane is judged by its own
history rather than a single plant-wide allowance."""

from typing import Any

from meltmark.store import Store
from meltmark.units import parse_date


def _day(text: str) -> Any:
    return parse_date(text[:10], "shipment date")


def shipment_rows(store: Store) -> list[dict[str, Any]]:
    """Every dispatched or delivered shipment with its
    customer, carrier and transit days where delivered."""
    rows = store.rows(
        "SELECT s.code, s.status, s.carrier, s.dispatched_at, "
        "s.delivered_at, c.code AS customer_code "
        "FROM shipments s JOIN customers c ON c.id = s.customer_id "
        "WHERE s.dispatched_at IS NOT NULL "
        "ORDER BY s.dispatched_at, s.code"
    )
    for row in rows:
        if row["delivered_at"]:
            row["transit_days"] = (
                _day(str(row["delivered_at"])) - _day(str(row["dispatched_at"]))
            ).days
        else:
            row["transit_days"] = None
        row["carrier"] = str(row["carrier"]).strip() or "unassigned"
    return rows


def percentile_days(values: list[int], pct: int) -> int | None:
    """Nearest-rank percentile of transit days."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, (pct * len(ordered) + 99) // 100)
    return ordered[min(rank, len(ordered)) - 1]


def carrier_profiles(store: Store) -> list[dict[str, Any]]:
    """Per-carrier transit profile: volume, median and p90
    transit, fastest and slowest lanes, still in transit."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in shipment_rows(store):
        grouped.setdefault(str(row["carrier"]), []).append(row)
    profiles: list[dict[str, Any]] = []
    for carrier, rows in grouped.items():
        delivered = [int(r["transit_days"]) for r in rows if r["transit_days"] is not None]
        profiles.append(
            {
                "carrier": carrier,
                "shipments": len(rows),
                "delivered": len(delivered),
                "in_transit": len(rows) - len(delivered),
                "median_transit_days": percentile_days(delivered, 50),
                "p90_transit_days": percentile_days(delivered, 90),
                "fastest_days": min(delivered) if delivered else None,
                "slowest_days": max(delivered) if delivered else None,
                "mean_transit_milli_days": (
                    sum(delivered) * 1000 // len(delivered) if delivered else None
                ),
            }
        )
    profiles.sort(key=lambda p: (-int(p["shipments"]), str(p["carrier"])))
    return profiles


def customer_profiles(store: Store) -> list[dict[str, Any]]:
    """Per-customer transit profile, most shipments first."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in shipment_rows(store):
        grouped.setdefault(str(row["customer_code"]), []).append(row)
    profiles: list[dict[str, Any]] = []
    for customer, rows in grouped.items():
        delivered = [int(r["transit_days"]) for r in rows if r["transit_days"] is not None]
        profiles.append(
            {
                "customer_code": customer,
                "shipments": len(rows),
                "delivered": len(delivered),
                "median_transit_days": percentile_days(delivered, 50),
                "p90_transit_days": percentile_days(delivered, 90),
                "carriers_used": sorted({str(r["carrier"]) for r in rows}),
            }
        )
    profiles.sort(key=lambda p: (-int(p["shipments"]), str(p["customer_code"])))
    return profiles
