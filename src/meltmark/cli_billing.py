"""Billing commands: invoices, credit notes, payments, receivables."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cli_common as cc
from meltmark import credit_notes, invoices, payments, receivables, specs
from meltmark.cli_common import Action, Handler, add_command, group_subparsers, ok
from meltmark.cli_common import parse_int_assignments
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp, parse_cents

_R = cc.REQUIRED
_E = cc.EMPTY_DEFAULT
_DATE = {"help": "YYYY-MM-DD"}


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    invoice = group_subparsers(sub, "invoice", "invoices against shipments", "invoice_command")
    add_command(
        invoice, "add", "draft an invoice for a dispatched shipment",
        ("--code", _R), ("--shipment", _R), ("--tax-pct", {"default": "0"}),
        ("--quantities", {"nargs": "*", "metavar": "LOT=QTY", "default": []}),
    )  # fmt: skip
    add_command(invoice, "show", "show one invoice with balance", "code")
    add_command(
        invoice, "list", "list invoices with balances",
        ("--status", {"choices": specs.INVOICE_STATUSES}), "--customer",
    )  # fmt: skip
    add_command(
        invoice, "issue", "issue a draft invoice", "code",
        ("--issued-at", _DATE), ("--terms-days", {"type": int, "default": 30}),
    )  # fmt: skip
    add_command(invoice, "void", "void an invoice no money moved against", "code")
    add_command(invoice, "ageing", "open balances by days overdue", ("--as-of", _DATE))
    add_command(
        invoice, "statement", "customer ledger with running balance", ("--customer", _R)
    )  # fmt: skip
    credit = group_subparsers(
        sub, "credit", "credit notes for defects and returns", "credit_command"
    )
    add_command(
        credit, "add", "raise a credit note (USD)",
        ("--code", _R), ("--customer", _R), ("--amount", _R), ("--reason", _R),
        "--invoice", "--ncr", ("--return-ref", _E),
    )  # fmt: skip
    add_command(credit, "show", "show one credit note", "code")
    add_command(
        credit, "list", "list credit notes",
        ("--status", {"choices": specs.CREDIT_NOTE_STATUSES}), "--customer",
    )  # fmt: skip
    add_command(credit, "apply", "apply a credit to its invoice", "code")
    add_command(credit, "void", "void an unapplied credit note", "code")
    payment = group_subparsers(
        sub, "payment", "customer payments and allocation", "payment_command"
    )
    add_command(
        payment, "add", "record a payment (USD)",
        ("--code", _R), ("--customer", _R), ("--amount", _R),
        ("--received-at", _DATE),
        ("--method", {"choices": specs.PAYMENT_METHODS, "default": "bank_transfer"}),
        ("--reference", _E),
    )  # fmt: skip
    add_command(payment, "show", "show one payment with allocations", "code")
    add_command(payment, "list", "list payments", "--customer")
    add_command(
        payment, "allocate", "allocate to open invoices", "code",
        ("--mode", {"choices": specs.ALLOCATION_MODES, "default": "oldest"}),
        ("--invoices", {"nargs": "*", "metavar": "CODE", "default": []}),
    )  # fmt: skip
    return {"invoice": _invoice, "credit": _credit, "payment": _payment}


def _quantities(items: list[str]) -> dict[str, int] | None:
    if not items:
        return None
    parsed = parse_int_assignments(items, "quantity", "an integer")
    return {lot.upper(): qty for lot, qty in parsed.items()}


def _invoice(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _INVOICE[args.invoice_command](store, config, args)


def _credit(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _CREDIT[args.credit_command](store, config, args)


def _payment(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _PAYMENT[args.payment_command](store, config, args)


_INVOICE: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        invoices.create_invoice(
            s,
            c.actor,
            a.code,
            a.shipment,
            tax_bp=parse_bp(a.tax_pct),
            quantities=_quantities(a.quantities),
        )
    ),
    "show": lambda s, c, a: ok(invoices.get_invoice(s, a.code)),
    "list": lambda s, c, a: ok({"invoices": invoices.list_invoices(s, a.status, a.customer)}),
    "issue": lambda s, c, a: ok(
        invoices.issue_invoice(s, c.actor, a.code, a.issued_at, a.terms_days)
    ),
    "void": lambda s, c, a: ok(invoices.void_invoice(s, c.actor, a.code)),
    "ageing": lambda s, c, a: ok(receivables.ageing_report(s, a.as_of)),
    "statement": lambda s, c, a: ok(receivables.customer_statement(s, a.customer)),
}

_CREDIT: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        credit_notes.create_credit_note(
            s,
            c.actor,
            a.code,
            a.customer,
            parse_cents(a.amount),
            a.reason,
            invoice_code=a.invoice,
            ncr_code=a.ncr,
            return_ref=a.return_ref,
        )
    ),
    "show": lambda s, c, a: ok(credit_notes.get_credit_note(s, a.code)),
    "list": lambda s, c, a: ok(
        {"credit_notes": credit_notes.list_credit_notes(s, a.status, a.customer)}
    ),
    "apply": lambda s, c, a: ok(credit_notes.apply_credit_note(s, c.actor, a.code)),
    "void": lambda s, c, a: ok(credit_notes.void_credit_note(s, c.actor, a.code)),
}

_PAYMENT: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        payments.record_payment(
            s,
            c.actor,
            a.code,
            a.customer,
            parse_cents(a.amount),
            received_at=a.received_at,
            method=a.method,
            reference=a.reference,
        )
    ),
    "show": lambda s, c, a: ok(payments.get_payment(s, a.code)),
    "list": lambda s, c, a: ok({"payments": payments.list_payments(s, a.customer)}),
    "allocate": lambda s, c, a: ok(
        payments.allocate_payment(s, c.actor, a.code, mode=a.mode, invoice_codes=a.invoices or None)
    ),
}
