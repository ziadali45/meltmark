"""Payment analytics: method mix, unallocated cash and
customers whose payments arrive without references.

Unallocated payment value is cash received that settles
nothing; left ageing it hides which invoices are really
paid, so it is named per payment."""

from typing import Any

from meltmark.store import Store


def payment_rows(store: Store) -> list[dict[str, Any]]:
    """Every payment with allocated total."""
    rows = store.rows(
        "SELECT p.id, p.code, c.code AS customer_code, "
        "p.amount_cents, p.method, p.reference, p.received_at "
        "FROM payments p JOIN customers c ON c.id = p.customer_id "
        "ORDER BY p.received_at, p.code"
    )
    store.attach_children(rows, "payment_allocations", "payment_id", "allocations", "id")
    for row in rows:
        row["allocated_cents"] = sum(int(a["amount_cents"]) for a in row["allocations"])
        row["unallocated_cents"] = int(row["amount_cents"]) - int(row["allocated_cents"])
    return rows


def method_profiles(store: Store) -> list[dict[str, Any]]:
    """Payment value and count per method."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in payment_rows(store):
        grouped.setdefault(str(row["method"]), []).append(row)
    total = sum(int(row["amount_cents"]) for rows in grouped.values() for row in rows)
    profiles: list[dict[str, Any]] = []
    for method, rows in grouped.items():
        amount = sum(int(row["amount_cents"]) for row in rows)
        profiles.append(
            {
                "method": method,
                "payments": len(rows),
                "amount_cents": amount,
                "share_bp": amount * 10_000 // total if total else 0,
                "without_reference": sum(1 for row in rows if not row["reference"]),
            }
        )
    profiles.sort(key=lambda p: (-int(p["amount_cents"]), str(p["method"])))
    return profiles


def report(store: Store) -> dict[str, Any]:
    """Payment picture: total received, unallocated cash
    named, and method mix."""
    rows = payment_rows(store)
    unallocated = [row for row in rows if int(row["unallocated_cents"]) > 0]
    return {
        "payments": len(rows),
        "amount_cents": sum(int(row["amount_cents"]) for row in rows),
        "unallocated_cents": sum(int(row["unallocated_cents"]) for row in unallocated),
        "unallocated": [row["code"] for row in unallocated],
        "without_reference": [row["code"] for row in rows if not row["reference"]],
        "methods": method_profiles(store),
    }
