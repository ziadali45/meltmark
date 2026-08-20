"""Goods-receipt analytics: certificate coverage on
received material and receipt mass by supplier.

Material received without a certificate reference cannot
be traced to a melt certificate later, so uncertified
receipts are named with their mass, not just counted."""

from typing import Any

from meltmark.store import Store


def receipt_rows(store: Store) -> list[dict[str, Any]]:
    """Every goods receipt with supplier where known."""
    return store.rows(
        "SELECT g.code, g.mass_g, g.cert_ref, g.received_at, "
        "s.code AS supplier_code FROM goods_receipts g "
        "LEFT JOIN material_lots m ON m.id = g.material_lot_id "
        "LEFT JOIN suppliers s ON s.id = m.supplier_id "
        "ORDER BY g.received_at, g.code"
    )


def supplier_profiles(store: Store) -> list[dict[str, Any]]:
    """Receipt mass and certificate coverage per supplier."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in receipt_rows(store):
        grouped.setdefault(str(row["supplier_code"] or "unknown"), []).append(row)
    profiles: list[dict[str, Any]] = []
    for supplier, rows in grouped.items():
        mass = sum(int(row["mass_g"]) for row in rows)
        certified = sum(int(row["mass_g"]) for row in rows if row["cert_ref"])
        profiles.append(
            {
                "supplier_code": supplier,
                "receipts": len(rows),
                "mass_g": mass,
                "certified_mass_g": certified,
                "certified_bp": certified * 10_000 // mass if mass else 0,
            }
        )
    profiles.sort(key=lambda p: (-int(p["mass_g"]), str(p["supplier_code"])))
    return profiles


def report(store: Store) -> dict[str, Any]:
    """Receipt picture: total mass, uncertified receipts
    named, and coverage by supplier."""
    rows = receipt_rows(store)
    uncertified = [row for row in rows if not row["cert_ref"]]
    mass = sum(int(row["mass_g"]) for row in rows)
    certified = sum(int(row["mass_g"]) for row in rows if row["cert_ref"])
    return {
        "receipts": len(rows),
        "mass_g": mass,
        "certified_bp": certified * 10_000 // mass if mass else 0,
        "uncertified": [row["code"] for row in uncertified],
        "uncertified_mass_g": sum(int(row["mass_g"]) for row in uncertified),
        "suppliers": supplier_profiles(store),
    }
