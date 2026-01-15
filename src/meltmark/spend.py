"""Purchasing spend analytics: where material money goes,
how concentrated it is among suppliers, and how much of
what was ordered has actually arrived.

Spend is valued from purchase-order lines at ordered
quantity and unit cost per kilogram. Concentration is read
with the Herfindahl index over supplier shares: a plant
buying most of its metal from one supplier carries a
supply risk no single order shows."""

from typing import Any

from meltmark.store import Store

EXCLUDED_STATUSES = ("draft", "cancelled")


def order_rows(store: Store) -> list[dict[str, Any]]:
    """Non-draft purchase orders with supplier, ordered and
    received value, and fill rate."""
    rows = store.rows(
        "SELECT p.code, p.status, p.ordered_at, s.code AS supplier_code, "
        "COALESCE(SUM(l.quantity_g), 0) AS ordered_g, "
        "COALESCE(SUM(l.received_g), 0) AS received_g, "
        "COALESCE(SUM(l.quantity_g * l.unit_cost_cents_per_kg / 1000), 0) "
        "AS ordered_cents, "
        "COALESCE(SUM(l.received_g * l.unit_cost_cents_per_kg / 1000), 0) "
        "AS received_cents, COUNT(l.id) AS lines "
        "FROM purchase_orders p JOIN suppliers s ON s.id = p.supplier_id "
        "LEFT JOIN po_lines l ON l.po_id = p.id "
        "GROUP BY p.id ORDER BY p.created_at, p.code"
    )
    kept = []
    for row in rows:
        if row["status"] in EXCLUDED_STATUSES:
            continue
        row["ordered_cents"] = int(row["ordered_cents"])
        row["received_cents"] = int(row["received_cents"])
        ordered_g = int(row["ordered_g"])
        row["fill_bp"] = int(row["received_g"]) * 10_000 // ordered_g if ordered_g else None
        kept.append(row)
    return kept


def supplier_profiles(store: Store) -> list[dict[str, Any]]:
    """Spend profile per supplier, largest ordered value
    first, with share of total spend."""
    rows = order_rows(store)
    total = sum(int(row["ordered_cents"]) for row in rows)
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(str(row["supplier_code"]), []).append(row)
    profiles: list[dict[str, Any]] = []
    for supplier, group in grouped.items():
        ordered = sum(int(row["ordered_cents"]) for row in group)
        received = sum(int(row["received_cents"]) for row in group)
        profiles.append(
            {
                "supplier_code": supplier,
                "orders": len(group),
                "ordered_cents": ordered,
                "received_cents": received,
                "share_bp": ordered * 10_000 // total if total else None,
                "value_fill_bp": received * 10_000 // ordered if ordered else None,
            }
        )
    profiles.sort(key=lambda p: (-int(p["ordered_cents"]), str(p["supplier_code"])))
    return profiles


def herfindahl_bp(profiles: list[dict[str, Any]]) -> int | None:
    """Herfindahl concentration over supplier spend shares,
    in basis points of the maximum: near 10000 is a single
    supplier, near zero is perfectly spread."""
    shares = [int(p["share_bp"]) for p in profiles if p["share_bp"] is not None]
    if not shares:
        return None
    return sum(share * share for share in shares) // 10_000


def concentration_band(herfindahl: int | None) -> str:
    """Concentration band for the Herfindahl index."""
    if herfindahl is None:
        return "no_spend"
    if herfindahl >= 2500:
        return "highly_concentrated"
    if herfindahl >= 1500:
        return "moderately_concentrated"
    return "spread"


def kind_profiles(store: Store) -> list[dict[str, Any]]:
    """Ordered spend per material kind across all orders."""
    rows = store.rows(
        "SELECT l.kind, SUM(l.quantity_g) AS ordered_g, "
        "SUM(l.received_g) AS received_g, "
        "SUM(l.quantity_g * l.unit_cost_cents_per_kg / 1000) AS ordered_cents "
        "FROM po_lines l JOIN purchase_orders p ON p.id = l.po_id "
        "WHERE p.status NOT IN ('draft', 'cancelled') "
        "GROUP BY l.kind ORDER BY ordered_cents DESC, l.kind"
    )
    total = sum(int(row["ordered_cents"] or 0) for row in rows)
    profiles = []
    for row in rows:
        ordered = int(row["ordered_cents"] or 0)
        profiles.append(
            {
                "kind": row["kind"],
                "ordered_g": int(row["ordered_g"] or 0),
                "received_g": int(row["received_g"] or 0),
                "ordered_cents": ordered,
                "share_bp": ordered * 10_000 // total if total else None,
            }
        )
    return profiles


def top_supplier_share_bp(profiles: list[dict[str, Any]], count: int) -> int | None:
    """Combined spend share of the largest suppliers."""
    shares = [int(p["share_bp"]) for p in profiles[:count] if p["share_bp"] is not None]
    return sum(shares) if shares else None


def report(store: Store) -> dict[str, Any]:
    """Spend picture: totals, concentration, top-supplier
    dependence and orders still largely unreceived."""
    rows = order_rows(store)
    profiles = supplier_profiles(store)
    index = herfindahl_bp(profiles)
    ordered = sum(int(row["ordered_cents"]) for row in rows)
    received = sum(int(row["received_cents"]) for row in rows)
    unfilled = [
        row["code"] for row in rows if row["fill_bp"] is not None and int(row["fill_bp"]) < 5000
    ]
    return {
        "orders": len(rows),
        "suppliers": len(profiles),
        "ordered_cents": ordered,
        "received_cents": received,
        "value_fill_bp": received * 10_000 // ordered if ordered else None,
        "herfindahl_bp": index,
        "concentration": concentration_band(index),
        "top_supplier_share_bp": top_supplier_share_bp(profiles, 1),
        "top_three_share_bp": top_supplier_share_bp(profiles, 3),
        "single_source": len(profiles) == 1 and ordered > 0,
        "largely_unfilled_orders": unfilled,
        "kinds": kind_profiles(store),
    }
