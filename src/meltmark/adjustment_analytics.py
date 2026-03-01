"""Inventory-adjustment analytics: shrinkage and gains by
reason and item, and repeat adjustments that point at a
counting or recording problem rather than real loss.

Net delta alone hides churn: an item adjusted up and down
all month nets near zero while its records are plainly
unreliable, so gross movement is reported beside net."""

from typing import Any

from meltmark.store import Store


def adjustment_rows(store: Store) -> list[dict[str, Any]]:
    """Every inventory adjustment in recorded order."""
    return store.rows(
        "SELECT code, item_kind, item_code, delta_qty, reason, "
        "approved_by, created_at FROM inventory_adjustments "
        "ORDER BY created_at, code"
    )


def reason_profiles(store: Store) -> list[dict[str, Any]]:
    """Net and gross adjustment quantity per reason."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in adjustment_rows(store):
        grouped.setdefault(str(row["reason"]), []).append(row)
    profiles: list[dict[str, Any]] = []
    for reason, rows in grouped.items():
        profiles.append(
            {
                "reason": reason,
                "adjustments": len(rows),
                "net_qty": sum(int(row["delta_qty"]) for row in rows),
                "gross_qty": sum(abs(int(row["delta_qty"])) for row in rows),
                "items": sorted({str(row["item_code"]) for row in rows}),
            }
        )
    profiles.sort(key=lambda p: (-int(p["gross_qty"]), str(p["reason"])))
    return profiles


def item_profiles(store: Store) -> list[dict[str, Any]]:
    """Adjustment profile per item, most gross movement
    first; repeat items are the record-keeping suspects."""
    grouped: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for row in adjustment_rows(store):
        grouped.setdefault((str(row["item_kind"]), str(row["item_code"])), []).append(row)
    profiles: list[dict[str, Any]] = []
    for (kind, code), rows in grouped.items():
        profiles.append(
            {
                "item_kind": kind,
                "item_code": code,
                "adjustments": len(rows),
                "net_qty": sum(int(row["delta_qty"]) for row in rows),
                "gross_qty": sum(abs(int(row["delta_qty"])) for row in rows),
                "reasons": sorted({str(row["reason"]) for row in rows}),
            }
        )
    profiles.sort(key=lambda p: (-int(p["gross_qty"]), str(p["item_code"])))
    return profiles


def report(store: Store) -> dict[str, Any]:
    """Adjustment picture: net shrinkage, gross churn and
    items adjusted repeatedly."""
    rows = adjustment_rows(store)
    items = item_profiles(store)
    return {
        "adjustments": len(rows),
        "net_qty": sum(int(row["delta_qty"]) for row in rows),
        "gross_qty": sum(abs(int(row["delta_qty"])) for row in rows),
        "shrinkage_qty": -sum(int(row["delta_qty"]) for row in rows if int(row["delta_qty"]) < 0),
        "repeat_items": [
            profile["item_code"] for profile in items if int(profile["adjustments"]) >= 3
        ],
        "reasons": reason_profiles(store),
    }
