"""Credit notes: money owed back to a customer for a defect or return.

A credit note must say why it exists — a nonconformance record or a
returns reference — and when linked to an invoice it cannot exceed what
that invoice still owes. Applying it settles that much of the invoice;
voiding is only possible before application."""

from typing import Any

from meltmark import customers, invoices, nonconformances, specs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store, utc_now
from meltmark.units import clean_code, clean_text, code_filter, require_positive

_SELECT = (
    "SELECT cn.*, c.code AS customer_code, i.code AS invoice_code, "
    "n.code AS ncr_code FROM credit_notes cn "
    "JOIN customers c ON c.id = cn.customer_id "
    "LEFT JOIN invoices i ON i.id = cn.invoice_id "
    "LEFT JOIN nonconformances n ON n.id = cn.ncr_id "
)


def create_credit_note(
    store: Store,
    actor: str | None,
    code: str,
    customer_code: str,
    amount_cents: int,
    reason: str,
    invoice_code: str | None = None,
    ncr_code: str | None = None,
    return_ref: str = "",
) -> dict[str, Any]:
    code = clean_code(code, "credit note code")
    require_positive(amount_cents, "credit amount")
    reason = clean_text(reason, "credit reason")
    if not ncr_code and not return_ref.strip():
        raise ValidationError("a credit note needs a nonconformance or a returns reference")
    with store.mutation(actor) as who:
        customer = customers.get_customer(store, customer_code)
        invoice_id = None
        if invoice_code:
            invoice = invoices.get_invoice(store, invoice_code)
            if invoice["customer_code"] != customer["code"]:
                raise ConflictError(
                    f"invoice {invoice['code']} belongs to {invoice['customer_code']}, "
                    f"not {customer['code']}"
                )
            if invoice["status"] in ("draft", "void"):
                raise ConflictError(f"invoice {invoice['code']} is {invoice['status']}")
            if amount_cents > int(invoice["balance_cents"]):
                raise ConflictError(
                    f"credit {amount_cents} exceeds invoice {invoice['code']} "
                    f"balance {invoice['balance_cents']}"
                )
            invoice_id = int(invoice["id"])
        ncr_id = None
        if ncr_code:
            ncr = nonconformances.get_ncr(store, ncr_code)
            ncr_id = int(ncr["id"])
        store.insert_unique(
            "INSERT INTO credit_notes (code, customer_id, invoice_id, ncr_id, return_ref, "
            "amount_cents, reason, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                code,
                customer["id"],
                invoice_id,
                ncr_id,
                return_ref.strip(),
                amount_cents,
                reason,
                utc_now(),
            ),
            "credit note",
            code,
        )
        store.audit(who, "create", "credit_note", code, f"{amount_cents}c {reason}")
    return get_credit_note(store, code)


def get_credit_note(store: Store, code: str) -> dict[str, Any]:
    cleaned = clean_code(code, "credit note code")
    return store.one_or_raise(_SELECT + "WHERE cn.code = ?", (cleaned,), "credit note", cleaned)


def list_credit_notes(
    store: Store, status: str | None = None, customer_code: str | None = None
) -> list[dict[str, Any]]:
    return store.filtered(
        _SELECT,
        [
            specs.member_filter("cn.status = ?", status, specs.CREDIT_NOTE_STATUSES, "status"),
            code_filter("c.code = ?", customer_code, "customer code"),
        ],
        "cn.code",
    )


def apply_credit_note(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    """Apply an issued credit to its invoice, settling that much of the
    balance. A credit without an invoice stays a customer-level balance
    and applying it is refused rather than silently doing nothing."""
    with store.mutation(actor) as who:
        note = get_credit_note(store, code)
        if note["status"] != "issued":
            raise ConflictError(f"credit note {note['code']} is {note['status']}")
        if note["invoice_id"] is None:
            raise ConflictError(f"credit note {note['code']} has no invoice to apply against")
        balance = invoices.invoice_balance(store, int(note["invoice_id"]))
        if int(note["amount_cents"]) > balance["balance_cents"]:
            raise ConflictError(
                f"credit {note['amount_cents']} exceeds invoice balance {balance['balance_cents']}"
            )
        store.conn.execute("UPDATE credit_notes SET status = 'applied' WHERE id = ?", (note["id"],))
        status = invoices.refresh_invoice_status(store, int(note["invoice_id"]))
        store.audit(who, "apply", "credit_note", note["code"], f"invoice now {status}")
    return get_credit_note(store, code)


def void_credit_note(store: Store, actor: str | None, code: str) -> dict[str, Any]:
    with store.mutation(actor) as who:
        note = get_credit_note(store, code)
        if note["status"] != "issued":
            raise ConflictError(f"credit note {note['code']} is {note['status']}; cannot void")
        store.conn.execute("UPDATE credit_notes SET status = 'void' WHERE id = ?", (note["id"],))
        store.audit(who, "void", "credit_note", note["code"])
    return get_credit_note(store, code)
