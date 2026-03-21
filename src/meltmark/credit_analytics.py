"""Credit-note analytics: value by reason and customer,
and notes issued without a return or NCR reference.

A credit note with no source reference is money given
back on trust; those are named so they can be traced or
challenged before the next one is issued."""

from typing import Any

from meltmark.store import Store


def credit_rows(store: Store) -> list[dict[str, Any]]:
    """Every credit note with its customer."""
    return store.rows(
        "SELECT n.code, c.code AS customer_code, n.amount_cents, "
        "n.reason, n.status, n.return_ref, n.ncr_id, n.created_at "
        "FROM credit_notes n JOIN customers c ON c.id = n.customer_id "
        "ORDER BY n.created_at, n.code"
    )


def reason_profiles(store: Store) -> list[dict[str, Any]]:
    """Credit value and count per reason."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in credit_rows(store):
        grouped.setdefault(str(row["reason"]), []).append(row)
    profiles: list[dict[str, Any]] = []
    for reason, rows in grouped.items():
        profiles.append(
            {
                "reason": reason,
                "notes": len(rows),
                "amount_cents": sum(int(row["amount_cents"]) for row in rows),
                "customers": sorted({str(row["customer_code"]) for row in rows}),
            }
        )
    profiles.sort(key=lambda p: (-int(p["amount_cents"]), str(p["reason"])))
    return profiles


def report(store: Store) -> dict[str, Any]:
    """Credit picture: total credited, unreferenced notes
    named, and value by reason."""
    rows = credit_rows(store)
    unreferenced = [row for row in rows if not row["return_ref"] and row["ncr_id"] is None]
    return {
        "notes": len(rows),
        "amount_cents": sum(int(row["amount_cents"]) for row in rows),
        "unreferenced": [row["code"] for row in unreferenced],
        "unreferenced_cents": sum(int(row["amount_cents"]) for row in unreferenced),
        "reasons": reason_profiles(store),
    }
