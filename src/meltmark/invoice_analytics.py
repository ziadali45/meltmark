"""Invoice analytics: billed value by customer and status,
overdue exposure at a date, and how much of what was billed
has actually been allocated from payments.

An invoice is only revenue when cash lands against it.
Joining invoices to payment allocations shows the gap
between billing and collection per customer, which is where
credit control earns its keep."""

from typing import Any

from meltmark.store import Store
from meltmark.units import as_of_date


def invoice_rows(store: Store) -> list[dict[str, Any]]:
    """Every invoice with its customer and allocated cash."""
    return store.rows(
        "SELECT i.code, c.code AS customer_code, i.status, "
        "i.subtotal_cents, i.tax_cents, i.total_cents, "
        "i.issued_at, i.due_date, "
        "COALESCE(SUM(a.amount_cents), 0) AS allocated_cents "
        "FROM invoices i JOIN customers c ON c.id = i.customer_id "
        "LEFT JOIN payment_allocations a ON a.invoice_id = i.id "
        "GROUP BY i.id ORDER BY i.created_at, i.code"
    )


def _outstanding(row: dict[str, Any]) -> int:
    return int(row["total_cents"]) - int(row["allocated_cents"])


def customer_profiles(store: Store) -> list[dict[str, Any]]:
    """Billed, allocated and outstanding cents per customer,
    largest outstanding first, with collection share."""
    by_customer: dict[str, list[dict[str, Any]]] = {}
    for row in invoice_rows(store):
        by_customer.setdefault(str(row["customer_code"]), []).append(row)
    profiles: list[dict[str, Any]] = []
    for customer, rows in by_customer.items():
        billed = sum(int(row["total_cents"]) for row in rows)
        allocated = sum(int(row["allocated_cents"]) for row in rows)
        profiles.append(
            {
                "customer_code": customer,
                "invoices": len(rows),
                "billed_cents": billed,
                "allocated_cents": allocated,
                "outstanding_cents": billed - allocated,
                "collected_bp": allocated * 10_000 // billed if billed else 0,
            }
        )
    profiles.sort(key=lambda p: (-int(p["outstanding_cents"]), str(p["customer_code"])))
    return profiles


def status_profiles(store: Store) -> list[dict[str, Any]]:
    """Invoice count and billed value per status."""
    by_status: dict[str, list[dict[str, Any]]] = {}
    for row in invoice_rows(store):
        by_status.setdefault(str(row["status"]), []).append(row)
    profiles: list[dict[str, Any]] = [
        {
            "status": status,
            "invoices": len(rows),
            "billed_cents": sum(int(row["total_cents"]) for row in rows),
            "outstanding_cents": sum(_outstanding(row) for row in rows),
        }
        for status, rows in by_status.items()
    ]
    profiles.sort(key=lambda p: (-int(p["billed_cents"]), str(p["status"])))
    return profiles


def overdue(store: Store, as_of: str | None = None) -> list[dict[str, Any]]:
    """Invoices past their due date with money still
    outstanding at the as-of date, oldest due first."""
    day = as_of_date(as_of).isoformat()
    rows = [
        row
        for row in invoice_rows(store)
        if row["due_date"] and str(row["due_date"]) < day and _outstanding(row) > 0
    ]
    rows.sort(key=lambda r: (str(r["due_date"]), str(r["code"])))
    return [
        {
            "code": row["code"],
            "customer_code": row["customer_code"],
            "due_date": row["due_date"],
            "total_cents": row["total_cents"],
            "outstanding_cents": _outstanding(row),
        }
        for row in rows
    ]


def report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    """Billing picture: total billed and outstanding,
    collection share, overdue invoices named, and the
    customer and status profiles."""
    rows = invoice_rows(store)
    billed = sum(int(row["total_cents"]) for row in rows)
    allocated = sum(int(row["allocated_cents"]) for row in rows)
    late = overdue(store, as_of)
    return {
        "as_of": as_of_date(as_of).isoformat(),
        "invoices": len(rows),
        "billed_cents": billed,
        "allocated_cents": allocated,
        "outstanding_cents": billed - allocated,
        "collected_bp": allocated * 10_000 // billed if billed else 0,
        "overdue": [row["code"] for row in late],
        "overdue_cents": sum(int(row["outstanding_cents"]) for row in late),
        "customers": customer_profiles(store),
        "statuses": status_profiles(store),
    }
