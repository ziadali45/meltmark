"""Billing commands: invoices, credit notes, payments, receivables."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import credit_notes, invoices, payments, receivables, specs
from meltmark.cli_common import Handler, parse_assignments
from meltmark.config import Config
from meltmark.errors import ValidationError
from meltmark.store import Store
from meltmark.units import parse_bp, parse_cents


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    invoice = sub.add_parser("invoice", help="invoices against shipments")
    invoice_sub = invoice.add_subparsers(dest="invoice_command", required=True)
    iadd = invoice_sub.add_parser("add", help="draft an invoice for a dispatched shipment")
    iadd.add_argument("--code", required=True)
    iadd.add_argument("--shipment", required=True)
    iadd.add_argument("--tax-pct", default="0")
    iadd.add_argument("--quantities", nargs="*", metavar="LOT=QTY", default=[])
    invoice_sub.add_parser("show", help="show one invoice with balance").add_argument("code")
    ilist = invoice_sub.add_parser("list", help="list invoices with balances")
    ilist.add_argument("--status", choices=specs.INVOICE_STATUSES)
    ilist.add_argument("--customer")
    issue = invoice_sub.add_parser("issue", help="issue a draft invoice")
    issue.add_argument("code")
    issue.add_argument("--issued-at", help="YYYY-MM-DD")
    issue.add_argument("--terms-days", type=int, default=30)
    invoice_sub.add_parser("void", help="void an invoice no money moved against").add_argument(
        "code"
    )
    ageing = invoice_sub.add_parser("ageing", help="open balances by days overdue")
    ageing.add_argument("--as-of", help="YYYY-MM-DD")
    statement = invoice_sub.add_parser("statement", help="customer ledger with running balance")
    statement.add_argument("--customer", required=True)

    credit = sub.add_parser("credit", help="credit notes for defects and returns")
    credit_sub = credit.add_subparsers(dest="credit_command", required=True)
    cadd = credit_sub.add_parser("add", help="raise a credit note (USD)")
    cadd.add_argument("--code", required=True)
    cadd.add_argument("--customer", required=True)
    cadd.add_argument("--amount", required=True)
    cadd.add_argument("--reason", required=True)
    cadd.add_argument("--invoice")
    cadd.add_argument("--ncr")
    cadd.add_argument("--return-ref", default="")
    credit_sub.add_parser("show", help="show one credit note").add_argument("code")
    clist = credit_sub.add_parser("list", help="list credit notes")
    clist.add_argument("--status", choices=specs.CREDIT_NOTE_STATUSES)
    clist.add_argument("--customer")
    credit_sub.add_parser("apply", help="apply a credit to its invoice").add_argument("code")
    credit_sub.add_parser("void", help="void an unapplied credit note").add_argument("code")

    payment = sub.add_parser("payment", help="customer payments and allocation")
    payment_sub = payment.add_subparsers(dest="payment_command", required=True)
    padd = payment_sub.add_parser("add", help="record a payment (USD)")
    padd.add_argument("--code", required=True)
    padd.add_argument("--customer", required=True)
    padd.add_argument("--amount", required=True)
    padd.add_argument("--received-at", help="YYYY-MM-DD")
    padd.add_argument("--method", choices=specs.PAYMENT_METHODS, default="bank_transfer")
    padd.add_argument("--reference", default="")
    payment_sub.add_parser("show", help="show one payment with allocations").add_argument("code")
    plist = payment_sub.add_parser("list", help="list payments")
    plist.add_argument("--customer")
    allocate = payment_sub.add_parser("allocate", help="allocate to open invoices")
    allocate.add_argument("code")
    allocate.add_argument("--mode", choices=specs.ALLOCATION_MODES, default="oldest")
    allocate.add_argument("--invoices", nargs="*", metavar="CODE", default=[])
    return {"invoice": _invoice, "credit": _credit, "payment": _payment}


def _quantities(items: list[str]) -> dict[str, int] | None:
    if not items:
        return None
    parsed: dict[str, int] = {}
    for lot, qty in parse_assignments(items, "quantities").items():
        try:
            parsed[lot.upper()] = int(qty)
        except ValueError as exc:
            raise ValidationError(
                f"quantity for lot {lot} must be an integer, got {qty!r}"
            ) from exc
    return parsed


def _invoice(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.invoice_command
    if command == "add":
        return (
            invoices.create_invoice(
                store,
                config.actor,
                args.code,
                args.shipment,
                tax_bp=parse_bp(args.tax_pct),
                quantities=_quantities(args.quantities),
            ),
            0,
        )
    if command == "show":
        return invoices.get_invoice(store, args.code), 0
    if command == "list":
        return {"invoices": invoices.list_invoices(store, args.status, args.customer)}, 0
    if command == "issue":
        return (
            invoices.issue_invoice(store, config.actor, args.code, args.issued_at, args.terms_days),
            0,
        )
    if command == "void":
        return invoices.void_invoice(store, config.actor, args.code), 0
    if command == "ageing":
        return receivables.ageing_report(store, args.as_of), 0
    return receivables.customer_statement(store, args.customer), 0


def _credit(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.credit_command
    if command == "add":
        return (
            credit_notes.create_credit_note(
                store,
                config.actor,
                args.code,
                args.customer,
                parse_cents(args.amount),
                args.reason,
                invoice_code=args.invoice,
                ncr_code=args.ncr,
                return_ref=args.return_ref,
            ),
            0,
        )
    if command == "show":
        return credit_notes.get_credit_note(store, args.code), 0
    if command == "list":
        return {
            "credit_notes": credit_notes.list_credit_notes(store, args.status, args.customer)
        }, 0
    if command == "apply":
        return credit_notes.apply_credit_note(store, config.actor, args.code), 0
    return credit_notes.void_credit_note(store, config.actor, args.code), 0


def _payment(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.payment_command
    if command == "add":
        return (
            payments.record_payment(
                store,
                config.actor,
                args.code,
                args.customer,
                parse_cents(args.amount),
                received_at=args.received_at,
                method=args.method,
                reference=args.reference,
            ),
            0,
        )
    if command == "show":
        return payments.get_payment(store, args.code), 0
    if command == "list":
        return {"payments": payments.list_payments(store, args.customer)}, 0
    return (
        payments.allocate_payment(
            store, config.actor, args.code, mode=args.mode, invoice_codes=args.invoices or None
        ),
        0,
    )
