"""Customer payments and their allocation to invoices.

A payment is recorded once, then allocated: explicitly to named
invoices, oldest-due-first, or proportionally across open balances with
largest-remainder splits so allocated cents sum exactly. Whatever cannot
be allocated stays as an unallocated customer balance — overpayment is
visible, never forced onto an invoice that does not owe it."""

from typing import Any

from meltmark import customers, invoices, specs
from meltmark.errors import ConflictError
from meltmark.store import Store, utc_now
from meltmark.units import (
    clean_code,
    code_filter,
    parse_date,
    require_positive,
    split_largest_remainder,
)

_SELECT = (
    "SELECT p.*, c.code AS customer_code FROM payments p JOIN customers c ON c.id = p.customer_id "
)


def record_payment(
    store: Store,
    actor: str | None,
    code: str,
    customer_code: str,
    amount_cents: int,
    received_at: str | None = None,
    method: str = "bank_transfer",
    reference: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "payment code")
    require_positive(amount_cents, "payment amount")
    method = specs.check_member(method, specs.PAYMENT_METHODS, "payment method")
    received = (
        parse_date(received_at, "received date").isoformat() if received_at else utc_now()[:10]
    )
    with store.mutation(actor) as who:
        customer = customers.get_customer(store, customer_code)
        store.insert_unique(
            "INSERT INTO payments (code, customer_id, amount_cents, method, reference, "
            "received_at, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (code, customer["id"], amount_cents, method, reference.strip(), received, utc_now()),
            "payment",
            code,
        )
        store.audit(who, "record", "payment", code, f"{amount_cents}c from {customer['code']}")
    return get_payment(store, code)


def get_payment(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "payment code")
    payment = store.one_or_raise(_SELECT + "WHERE p.code = ?", (cleaned,), "payment", cleaned)
    payment["allocations"] = store.rows(
        "SELECT i.code AS invoice_code, pa.amount_cents FROM payment_allocations pa "
        "JOIN invoices i ON i.id = pa.invoice_id WHERE pa.payment_id = ? "
        "ORDER BY i.due_date, i.code",
        (payment["id"],),
    )
    allocated = sum(int(row["amount_cents"]) for row in payment["allocations"])
    payment["allocated_cents"] = allocated
    payment["unallocated_cents"] = int(payment["amount_cents"]) - allocated
    return payment


def list_payments(store: Store, customer_code: str | None = None) -> list[dict[str, Any]]:
    rows = store.filtered(
        _SELECT,
        [code_filter("c.code = ?", customer_code, "customer code")],
        "p.received_at, p.code",
    )
    for row in rows:
        allocated = store.aggregate(
            "SELECT COALESCE(SUM(amount_cents), 0) AS cents FROM payment_allocations "
            "WHERE payment_id = ?",
            (row["id"],),
        )["cents"]
        row["allocated_cents"] = int(allocated)
        row["unallocated_cents"] = int(row["amount_cents"]) - int(allocated)
    return rows


def _open_invoices(store: Store, customer_id: int) -> list[dict[str, Any]]:
    rows = store.rows(
        "SELECT i.id, i.code, i.due_date FROM invoices i WHERE i.customer_id = ? "
        "AND i.status IN ('issued', 'partially_paid') ORDER BY i.due_date, i.code",
        (customer_id,),
    )
    open_rows = []
    for row in rows:
        balance = invoices.invoice_balance(store, int(row["id"]))["balance_cents"]
        if balance > 0:
            row["balance_cents"] = balance
            open_rows.append(row)
    return open_rows


def allocate_payment(
    store: Store,
    actor: str | None,
    code: str,
    mode: str = "oldest",
    invoice_codes: list[str] | None = None,
) -> dict[str, Any]:
    """Allocate a payment's unallocated remainder. Explicit invoice codes
    are filled in the order given; ``oldest`` fills by due date;
    ``proportional`` splits across open balances by largest remainder,
    capped at each balance with any excess redistributed oldest-first."""
    mode = specs.check_member(mode, specs.ALLOCATION_MODES, "allocation mode")
    with store.mutation(actor) as who:
        payment = get_payment(store, code)
        remaining = int(payment["unallocated_cents"])
        if remaining <= 0:
            raise ConflictError(f"payment {payment['code']} is fully allocated")
        targets = _targets(store, payment, mode, invoice_codes)
        if not targets:
            raise ConflictError(f"customer {payment['customer_code']} has no open invoices")
        shares = _shares(remaining, targets, mode, invoice_codes)
        for target, share in zip(targets, shares, strict=True):
            if share <= 0:
                continue
            existing = store.one(
                "SELECT id FROM payment_allocations WHERE payment_id = ? AND invoice_id = ?",
                (payment["id"], target["id"]),
            )
            if existing:
                store.conn.execute(
                    "UPDATE payment_allocations SET amount_cents = amount_cents + ? WHERE id = ?",
                    (share, existing["id"]),
                )
            else:
                store.conn.execute(
                    "INSERT INTO payment_allocations (payment_id, invoice_id, amount_cents) "
                    "VALUES (?, ?, ?)",
                    (payment["id"], target["id"], share),
                )
            invoices.refresh_invoice_status(store, int(target["id"]))
        store.audit(who, "allocate", "payment", payment["code"], f"{mode} {sum(shares)}c")
    return get_payment(store, code)


def _targets(
    store: Store,
    payment: dict[str, Any],
    mode: str,
    invoice_codes: list[str] | None,
) -> list[dict[str, Any]]:
    if invoice_codes:
        targets = []
        for invoice_code in invoice_codes:
            invoice = invoices.get_invoice(store, invoice_code)
            if invoice["customer_code"] != payment["customer_code"]:
                raise ConflictError(
                    f"invoice {invoice['code']} belongs to {invoice['customer_code']}, "
                    f"payment is from {payment['customer_code']}"
                )
            if invoice["status"] not in ("issued", "partially_paid"):
                raise ConflictError(f"invoice {invoice['code']} is {invoice['status']}")
            if int(invoice["balance_cents"]) <= 0:
                raise ConflictError(f"invoice {invoice['code']} owes nothing")
            targets.append(
                {
                    "id": invoice["id"],
                    "code": invoice["code"],
                    "balance_cents": invoice["balance_cents"],
                }
            )
        return targets
    return _open_invoices(store, int(payment["customer_id"]))


def _shares(
    remaining: int,
    targets: list[dict[str, Any]],
    mode: str,
    invoice_codes: list[str] | None,
) -> list[int]:
    balances = [int(target["balance_cents"]) for target in targets]
    if mode == "proportional" and not invoice_codes:
        shares = split_largest_remainder(min(remaining, sum(balances)), balances)
        # A proportional share can exceed a small balance when the payment
        # covers most of the total; cap and push the excess oldest-first.
        excess = 0
        for index, balance in enumerate(balances):
            if shares[index] > balance:
                excess += shares[index] - balance
                shares[index] = balance
        for index, balance in enumerate(balances):
            room = balance - shares[index]
            add = min(room, excess)
            shares[index] += add
            excess -= add
        return shares
    shares = []
    left = remaining
    for balance in balances:
        share = min(left, balance)
        shares.append(share)
        left -= share
    return shares
