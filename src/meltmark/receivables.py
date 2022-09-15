"""Receivables: invoice ageing and the customer statement.

Ageing buckets open invoice balances by days past due date — current,
1-30, 31-60, 61-90, over 90 — computed in SQL from allocations and
applied credits, so a partly paid invoice ages only what it still owes.
The statement is the chronological ledger for one customer with a
running balance."""

from datetime import date
from typing import Any

from meltmark import customers
from meltmark.store import Store
from meltmark.units import parse_date

_BUCKETS = ("current", "days_1_30", "days_31_60", "days_61_90", "over_90")


def ageing_report(store: Store, as_of: str | None = None) -> dict[str, Any]:
    today = parse_date(as_of, "as of") if as_of else date.today()
    rows = store.rows(
        "SELECT c.code AS customer_code, i.code AS invoice_code, i.due_date, "
        "i.total_cents - COALESCE(pa.paid, 0) - COALESCE(cn.credited, 0) AS balance_cents, "
        "CAST(julianday(?) - julianday(i.due_date) AS INTEGER) AS days_overdue "
        "FROM invoices i JOIN customers c ON c.id = i.customer_id "
        "LEFT JOIN (SELECT invoice_id, SUM(amount_cents) AS paid FROM payment_allocations "
        "           GROUP BY invoice_id) pa ON pa.invoice_id = i.id "
        "LEFT JOIN (SELECT invoice_id, SUM(amount_cents) AS credited FROM credit_notes "
        "           WHERE status = 'applied' GROUP BY invoice_id) cn ON cn.invoice_id = i.id "
        "WHERE i.status IN ('issued', 'partially_paid') ORDER BY c.code, i.due_date, i.code",
        (today.isoformat(),),
    )
    by_customer: dict[str, dict[str, Any]] = {}
    for row in rows:
        if int(row["balance_cents"]) <= 0:
            continue
        entry = by_customer.setdefault(
            row["customer_code"],
            {"customer_code": row["customer_code"], **{bucket: 0 for bucket in _BUCKETS}},
        )
        overdue = int(row["days_overdue"] or 0)
        bucket = (
            "current"
            if overdue <= 0
            else "days_1_30"
            if overdue <= 30
            else "days_31_60"
            if overdue <= 60
            else "days_61_90"
            if overdue <= 90
            else "over_90"
        )
        entry[bucket] += int(row["balance_cents"])
        entry.setdefault("invoices", []).append(
            {
                "invoice_code": row["invoice_code"],
                "due_date": row["due_date"],
                "balance_cents": int(row["balance_cents"]),
                "days_overdue": max(overdue, 0),
                "bucket": bucket,
            }
        )
    customers_out = []
    for entry in by_customer.values():
        entry["total_cents"] = sum(int(entry[bucket]) for bucket in _BUCKETS)
        customers_out.append(entry)
    totals = {bucket: sum(int(e[bucket]) for e in customers_out) for bucket in _BUCKETS}
    totals["total_cents"] = sum(totals.values())
    return {"as_of": today.isoformat(), "customers": customers_out, "totals": totals}


def customer_statement(store: Store, customer_code: str) -> dict[str, Any]:
    """Invoices, payments and credit notes in date order. Invoices debit,
    payments and applied credits credit; draft/void documents are listed
    for completeness but move no money."""
    customer = customers.get_customer(store, customer_code)
    entries: list[dict[str, Any]] = []
    for row in store.rows(
        "SELECT code, status, issued_at, created_at, total_cents FROM invoices "
        "WHERE customer_id = ? ORDER BY COALESCE(issued_at, substr(created_at, 1, 10)), code",
        (customer["id"],),
    ):
        live = row["status"] not in ("draft", "void")
        entries.append(
            {
                "date": row["issued_at"] or row["created_at"][:10],
                "kind": "invoice",
                "code": row["code"],
                "status": row["status"],
                "debit_cents": int(row["total_cents"]) if live else 0,
                "credit_cents": 0,
            }
        )
    for row in store.rows(
        "SELECT code, received_at, amount_cents, method, reference FROM payments "
        "WHERE customer_id = ? ORDER BY received_at, code",
        (customer["id"],),
    ):
        entries.append(
            {
                "date": row["received_at"],
                "kind": "payment",
                "code": row["code"],
                "status": row["method"],
                "debit_cents": 0,
                "credit_cents": int(row["amount_cents"]),
            }
        )
    for row in store.rows(
        "SELECT code, status, amount_cents, substr(created_at, 1, 10) AS day "
        "FROM credit_notes WHERE customer_id = ? ORDER BY created_at, code",
        (customer["id"],),
    ):
        entries.append(
            {
                "date": row["day"],
                "kind": "credit_note",
                "code": row["code"],
                "status": row["status"],
                "debit_cents": 0,
                "credit_cents": int(row["amount_cents"]) if row["status"] == "applied" else 0,
            }
        )
    entries.sort(key=lambda entry: (entry["date"], entry["kind"], entry["code"]))
    balance = 0
    for entry in entries:
        balance += int(entry["debit_cents"]) - int(entry["credit_cents"])
        entry["balance_cents"] = balance
    return {
        "customer_code": customer["code"],
        "customer_name": customer["name"],
        "entries": entries,
        "balance_cents": balance,
    }
