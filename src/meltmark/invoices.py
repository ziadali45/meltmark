"""Invoices raised against shipments.

An invoice can never exceed shipped value: each line invoices at most
the shipped quantity not already invoiced on a live invoice, priced at
the order's unit price (which an accepted quotation set). Tax is basis
points of the subtotal, rounded half up once on the invoice total and
split across lines by largest remainder so line tax sums to invoice tax.
Money is integer cents throughout; fractional cents never enter."""

from datetime import date, timedelta
from typing import Any

from meltmark import shipments, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import (
    bp_amount,
    clean_code,
    code_filter,
    parse_date,
    require_non_negative,
    split_largest_remainder,
)

_PAID = "COALESCE((SELECT SUM(amount_cents) FROM payment_allocations WHERE invoice_id = i.id), 0)"
_CREDITED = (
    "COALESCE((SELECT SUM(amount_cents) FROM credit_notes "
    "WHERE invoice_id = i.id AND status = 'applied'), 0)"
)
_SELECT = (
    "SELECT i.*, c.code AS customer_code, s.code AS shipment_code, "
    f"{_PAID} AS paid_cents, {_CREDITED} AS credited_cents, "
    f"i.total_cents - {_PAID} - {_CREDITED} AS balance_cents "
    "FROM invoices i "
    "JOIN customers c ON c.id = i.customer_id JOIN shipments s ON s.id = i.shipment_id "
)


def invoiced_quantity(store: Store, shipment_line_id: int) -> int:
    row = store.aggregate(
        "SELECT COALESCE(SUM(il.quantity), 0) AS qty FROM invoice_lines il "
        "JOIN invoices i ON i.id = il.invoice_id "
        "WHERE il.shipment_line_id = ? AND i.status != 'void'",
        (shipment_line_id,),
    )
    return int(row["qty"])


def invoice_balance(store: Store, invoice_id: int) -> dict[str, int]:
    """Total, paid by allocation, credited, and still owed, in cents."""
    row = store.aggregate(
        f"SELECT i.total_cents, {_PAID} AS paid_cents, "
        f"{_CREDITED} AS credited_cents FROM invoices i WHERE i.id = ?",
        (invoice_id,),
    )
    owed = int(row["total_cents"]) - int(row["paid_cents"]) - int(row["credited_cents"])
    return {
        "total_cents": int(row["total_cents"]),
        "paid_cents": int(row["paid_cents"]),
        "credited_cents": int(row["credited_cents"]),
        "balance_cents": owed,
    }


def refresh_invoice_status(store: Store, invoice_id: int) -> str:
    """Recompute issued/partially_paid/paid from allocations and credits.
    Draft and void invoices are never touched by money movement."""
    row = store.one_or_raise(
        "SELECT status FROM invoices WHERE id = ?", (invoice_id,), "invoice", str(invoice_id)
    )
    if row["status"] in ("draft", "void"):
        return str(row["status"])
    balance = invoice_balance(store, invoice_id)
    settled = balance["paid_cents"] + balance["credited_cents"]
    if balance["balance_cents"] <= 0:
        status = "paid"
    elif settled > 0:
        status = "partially_paid"
    else:
        status = "issued"
    store.conn.execute("UPDATE invoices SET status = ? WHERE id = ?", (status, invoice_id))
    return status


def create_invoice(
    store: Store,
    actor: str | None,
    code: str,
    shipment_code: str,
    tax_bp: int = 0,
    quantities: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Draft an invoice for a dispatched/delivered shipment. Without
    ``quantities`` every uninvoiced shipped casting is invoiced; with it,
    only the named lots and counts — never more than shipped."""
    code = clean_code(code, "invoice code")
    require_non_negative(tax_bp, "tax basis points")
    if tax_bp > 10_000:
        raise ValidationError(f"tax {tax_bp} bp exceeds 100%")
    with store.mutation(actor) as who:
        shipment = shipments.get_shipment(store, shipment_code)
        if shipment["status"] not in ("dispatched", "delivered"):
            raise ConflictError(
                f"shipment {shipment['code']} is {shipment['status']}; invoice after dispatch"
            )
        wanted = _wanted_lines(store, shipment, quantities)
        if not wanted:
            raise ConflictError(f"shipment {shipment['code']} has nothing left to invoice")
        subtotal = sum(qty * int(line["unit_price_cents"]) for line, qty in wanted)
        tax = bp_amount(subtotal, tax_bp)
        invoice_id = store.insert_unique(
            "INSERT INTO invoices (code, customer_id, shipment_id, tax_bp, subtotal_cents, "
            "tax_cents, total_cents, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                shipment["customer_id"],
                shipment["id"],
                tax_bp,
                subtotal,
                tax,
                subtotal + tax,
                utc_now(),
            ),
            "invoice",
            code,
        )
        amounts = [qty * int(line["unit_price_cents"]) for line, qty in wanted]
        line_tax = split_largest_remainder(tax, amounts) if tax else [0] * len(wanted)
        for (line, qty), amount, tax_share in zip(wanted, amounts, line_tax, strict=True):
            store.conn.execute(
                "INSERT INTO invoice_lines (invoice_id, shipment_line_id, quantity, "
                "unit_price_cents, amount_cents, tax_cents) VALUES (?, ?, ?, ?, ?, ?)",
                (invoice_id, line["id"], qty, line["unit_price_cents"], amount, tax_share),
            )
        store.audit(
            who, "create", "invoice", code, f"shipment={shipment['code']} total={subtotal + tax}"
        )
    return get_invoice(store, code)


def _wanted_lines(
    store: Store, shipment: dict[str, Any], quantities: dict[str, int] | None
) -> list[tuple[dict[str, Any], int]]:
    by_lot = {line["lot_code"]: line for line in shipment["lines"]}
    if quantities is not None:
        unknown = set(quantities) - set(by_lot)
        if unknown:
            raise ValidationError(f"shipment {shipment['code']} has no lots {sorted(unknown)}")
    wanted: list[tuple[dict[str, Any], int]] = []
    for line in shipment["lines"]:
        remaining = int(line["quantity"]) - invoiced_quantity(store, int(line["id"]))
        qty = quantities.get(line["lot_code"], 0) if quantities is not None else remaining
        require_non_negative(qty, f"invoice quantity for lot {line['lot_code']}")
        if qty > remaining:
            raise ConflictError(
                f"lot {line['lot_code']} has {remaining} uninvoiced shipped castings, "
                f"cannot invoice {qty}"
            )
        if qty:
            wanted.append((line, qty))
    return wanted


def get_invoice(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "invoice code")
    invoice = store.one_or_raise(_SELECT + "WHERE i.code = ?", (cleaned,), "invoice", cleaned)
    invoice["lines"] = store.rows(
        "SELECT il.*, l.code AS lot_code, o.code AS order_code, o.part_number "
        "FROM invoice_lines il JOIN shipment_lines sl ON sl.id = il.shipment_line_id "
        "JOIN lots l ON l.id = sl.lot_id JOIN orders o ON o.id = sl.order_id "
        "WHERE il.invoice_id = ? ORDER BY il.id",
        (invoice["id"],),
    )
    return invoice


def open_invoice_balances(store: Store, customer_id: int) -> list[dict[str, Any]]:
    """Issued invoices still owed by one customer, oldest due first.

    One query: balances are computed in SQL, never per row."""
    return store.rows(
        "SELECT i.id, i.code, i.due_date, "
        f"i.total_cents - {_PAID} - {_CREDITED} AS balance_cents "
        "FROM invoices i WHERE i.customer_id = ? "
        "AND i.status IN ('issued', 'partially_paid') "
        f"AND i.total_cents - {_PAID} - {_CREDITED} > 0 "
        "ORDER BY i.due_date, i.code",
        (customer_id,),
    )


def list_invoices(
    store: Store, status: str | None = None, customer_code: str | None = None
) -> list[dict[str, Any]]:
    rows = store.filtered(
        _SELECT,
        [
            specs.member_filter("i.status = ?", status, specs.INVOICE_STATUSES, "status"),
            code_filter("c.code = ?", customer_code, "customer code"),
        ],
        "i.code",
    )
    return rows


def issue_invoice(
    store: Store,
    actor: str | None,
    code: str,
    issued_at: str | None = None,
    terms_days: int = 30,
) -> dict[str, Any]:
    require_non_negative(terms_days, "payment terms days")
    issued = parse_date(issued_at, "issued date") if issued_at else date.today()
    with store.mutation(actor) as who:
        invoice = get_invoice(store, code)
        if invoice["status"] != "draft":
            raise ConflictError(f"invoice {invoice['code']} is {invoice['status']}; cannot issue")
        due = (issued + timedelta(days=terms_days)).isoformat()
        store.conn.execute(
            "UPDATE invoices SET status = 'issued', issued_at = ?, due_date = ? WHERE id = ?",
            (issued.isoformat(), due, invoice["id"]),
        )
        store.audit(who, "issue", "invoice", invoice["code"], f"due {due}")
    return get_invoice(store, code)


def void_invoice(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Void an invoice no money has moved against. Its quantities become
    invoiceable again; a paid invoice is corrected by credit note instead."""
    with store.mutation(actor) as who:
        invoice = get_invoice(store, code)
        if invoice["status"] == "void":
            raise ConflictError(f"invoice {invoice['code']} is already void")
        if invoice["paid_cents"] or invoice["credited_cents"]:
            raise ConflictError(
                f"invoice {invoice['code']} has payments or credits; credit it instead of voiding"
            )
        store.conn.execute("UPDATE invoices SET status = 'void' WHERE id = ?", (invoice["id"],))
        store.audit(who, "void", "invoice", invoice["code"])
    return get_invoice(store, code)
