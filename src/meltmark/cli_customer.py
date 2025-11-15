"""Customer-facing commands: consignment stock accounts with
their deliveries, withdrawals, returns and counts, and metal
surcharge indexes quoted to customers. Freight groups join
this module as they are built."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import consignment, freight, returnables, specs, surcharge
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Actions, Command, Config, Store, group_register, ok

_CONSIGNMENT_COMMANDS: tuple[Command, ...] = (
    (
        "account-create",
        "open a consignment account for a part at a customer site",
        ("--code", _REQ),
        ("--customer", _REQ),
        ("--part", _REQ),
        ("--site", _EMPTY),
        ("--unit-price-cents", {"type": int, "default": 0}),
        ("--min-quantity", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "account-list",
        "list consignment accounts with book stock",
        ("--customer", _EMPTY),
        ("--status", {"choices": specs.CONSIGNMENT_STATUSES}),
    ),
    ("account-show", "show one account with its events", "code"),
    (
        "account-status",
        "move an account to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.CONSIGNMENT_STATUSES}),
    ),
    (
        "event-record",
        "record a delivery, withdrawal, return or count; exit 1 below minimum",
        ("--code", _REQ),
        ("--account", _REQ),
        ("--kind", {"required": True, "choices": specs.CONSIGNMENT_EVENT_KINDS}),
        ("--quantity", {"required": True, "type": int}),
        ("--event-on", _EMPTY),
        ("--reference", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "stock value, below-minimum accounts and count variances"),
)


def _event_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    account = consignment.record_event(
        s,
        c.actor,
        a.code,
        a.account,
        a.kind,
        a.quantity,
        event_on=a.event_on or None,
        reference=a.reference,
        notes=a.notes,
    )
    bad = account["below_minimum"] or bool(account["count_variance"])
    return account, 1 if bad else 0


def _consignment_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = consignment.report(s)
    bad = report["below_minimum"] or report["count_variances"]
    return report, 1 if bad else 0


_CONSIGNMENT_ACTIONS: Actions = {
    "account-create": lambda s, c, a: ok(
        consignment.create_account(
            s,
            c.actor,
            a.code,
            a.customer,
            a.part,
            site=a.site,
            unit_price_cents=a.unit_price_cents,
            min_quantity=a.min_quantity,
            notes=a.notes,
        )
    ),
    "account-list": lambda s, c, a: ok(
        {"accounts": consignment.list_accounts(s, a.customer or None, a.status)}
    ),
    "account-show": lambda s, c, a: ok(consignment.get_account(s, a.code)),
    "account-status": lambda s, c, a: ok(
        consignment.set_account_status(s, c.actor, a.code, a.status)
    ),
    "event-record": _event_record,
    "report": _consignment_report,
}

_SURCHARGE_COMMANDS: tuple[Command, ...] = (
    (
        "index-create",
        "register a surcharge index with its base price",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--metal", {"required": True, "choices": specs.SURCHARGE_METALS}),
        ("--base-cents-per-kg", {"required": True, "type": int}),
        ("--notes", _EMPTY),
    ),
    (
        "index-list",
        "list surcharge indexes with movement",
        ("--metal", {"choices": specs.SURCHARGE_METALS}),
        ("--status", {"choices": specs.SURCHARGE_INDEX_STATUSES}),
    ),
    ("index-show", "show one index with its period points", "code"),
    (
        "index-status",
        "move an index to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.SURCHARGE_INDEX_STATUSES}),
    ),
    (
        "point-record",
        "record one period value, once per period",
        ("--code", _REQ),
        ("--index", _REQ),
        ("--period", _REQ),
        ("--value-cents-per-kg", {"required": True, "type": int}),
        ("--notes", _EMPTY),
    ),
    (
        "quote",
        "surcharge for one weight at the latest period",
        "code",
        ("--weight-kg", {"required": True, "type": int}),
        ("--pass-through-falls", {"action": "store_true"}),
    ),
    ("report", "movement by index; exit 1 when an index has no points"),
)


def _surcharge_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = surcharge.surcharge_report(s)
    return report, 1 if report["without_points"] else 0


_SURCHARGE_ACTIONS: Actions = {
    "index-create": lambda s, c, a: ok(
        surcharge.create_index(
            s, c.actor, a.code, a.name, a.metal, a.base_cents_per_kg, notes=a.notes
        )
    ),
    "index-list": lambda s, c, a: ok({"indexes": surcharge.list_indexes(s, a.metal, a.status)}),
    "index-show": lambda s, c, a: ok(surcharge.get_index(s, a.code)),
    "index-status": lambda s, c, a: ok(surcharge.set_index_status(s, c.actor, a.code, a.status)),
    "point-record": lambda s, c, a: ok(
        surcharge.record_point(
            s, c.actor, a.code, a.index, a.period, a.value_cents_per_kg, notes=a.notes
        )
    ),
    "quote": lambda s, c, a: ok(
        surcharge.quote_surcharge(s, a.code, a.weight_kg, a.pass_through_falls)
    ),
    "report": _surcharge_report,
}

_FREIGHT_COMMANDS: tuple[Command, ...] = (
    (
        "carrier-create",
        "register a carrier the foundry books freight with",
        ("--code", _REQ),
        ("--name", _REQ),
        ("--kind", {"choices": specs.CARRIER_KINDS, "default": "road"}),
        ("--payment-terms-days", {"type": int, "default": 30}),
        ("--insurance-limit-cents", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "carrier-list",
        "list carriers with booking totals",
        ("--kind", {"choices": specs.CARRIER_KINDS}),
        ("--status", {"choices": specs.CARRIER_STATUSES}),
    ),
    ("carrier-show", "show one carrier with its bookings", "code"),
    (
        "carrier-status",
        "move a carrier to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.CARRIER_STATUSES}),
    ),
    (
        "booking-create",
        "book one lane movement at the quoted price",
        ("--code", _REQ),
        ("--carrier", _REQ),
        ("--origin", _REQ),
        ("--destination", _REQ),
        ("--weight-kg", {"required": True, "type": int}),
        ("--quoted-cents", {"required": True, "type": int}),
        ("--booked-on", _EMPTY),
        ("--promised-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "booking-list",
        "list freight bookings",
        ("--carrier", _EMPTY),
        ("--status", {"choices": specs.FREIGHT_BOOKING_STATUSES}),
    ),
    ("booking-show", "show one booking with its claims", "code"),
    (
        "booking-status",
        "move a booking to a new status",
        "code",
        ("--status", {"required": True, "choices": specs.FREIGHT_BOOKING_STATUSES}),
    ),
    (
        "delivery-record",
        "record arrival and invoice; exit 1 over quote or late",
        "code",
        ("--invoiced-cents", {"required": True, "type": int}),
        ("--delivered-on", _EMPTY),
    ),
    (
        "claim-open",
        "open a damage, loss, delay or shortage claim",
        ("--code", _REQ),
        ("--booking", _REQ),
        ("--kind", {"required": True, "choices": specs.FREIGHT_CLAIM_KINDS}),
        ("--claimed-cents", {"required": True, "type": int}),
        ("--opened-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    (
        "claim-settle",
        "settle or reject a claim with its recovery",
        "code",
        ("--status", {"required": True, "choices": ("accepted", "rejected", "settled")}),
        ("--recovered-cents", {"type": int, "default": 0}),
        ("--settled-on", _EMPTY),
    ),
    ("report", "freight spend, over-invoicing, lateness and open claims"),
)


def _delivery_record(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    booking = freight.record_delivery(
        s, c.actor, a.code, a.invoiced_cents, delivered_on=a.delivered_on or None
    )
    bad = int(booking["invoice_variance_cents"] or 0) > 0 or bool(booking["late_days"])
    return booking, 1 if bad else 0


def _freight_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = freight.report(s)
    bad = report["over_invoiced"] or report["late_deliveries"] or report["open_claims"]
    return report, 1 if bad else 0


_FREIGHT_ACTIONS: Actions = {
    "carrier-create": lambda s, c, a: ok(
        freight.create_carrier(
            s,
            c.actor,
            a.code,
            a.name,
            kind=a.kind,
            payment_terms_days=a.payment_terms_days,
            insurance_limit_cents=a.insurance_limit_cents,
            notes=a.notes,
        )
    ),
    "carrier-list": lambda s, c, a: ok({"carriers": freight.list_carriers(s, a.kind, a.status)}),
    "carrier-show": lambda s, c, a: ok(freight.get_carrier(s, a.code)),
    "carrier-status": lambda s, c, a: ok(freight.set_carrier_status(s, c.actor, a.code, a.status)),
    "booking-create": lambda s, c, a: ok(
        freight.create_booking(
            s,
            c.actor,
            a.code,
            a.carrier,
            a.origin,
            a.destination,
            a.weight_kg,
            a.quoted_cents,
            booked_on=a.booked_on or None,
            promised_on=a.promised_on or None,
            notes=a.notes,
        )
    ),
    "booking-list": lambda s, c, a: ok(
        {"bookings": freight.list_bookings(s, a.carrier or None, a.status)}
    ),
    "booking-show": lambda s, c, a: ok(freight.get_booking(s, a.code)),
    "booking-status": lambda s, c, a: ok(freight.set_booking_status(s, c.actor, a.code, a.status)),
    "delivery-record": _delivery_record,
    "claim-open": lambda s, c, a: ok(
        freight.open_claim(
            s,
            c.actor,
            a.code,
            a.booking,
            a.kind,
            a.claimed_cents,
            opened_on=a.opened_on or None,
            notes=a.notes,
        )
    ),
    "claim-settle": lambda s, c, a: ok(
        freight.settle_claim(
            s,
            c.actor,
            a.code,
            a.status,
            recovered_cents=a.recovered_cents,
            settled_on=a.settled_on or None,
        )
    ),
    "report": _freight_report,
}

_RETURNABLE_COMMANDS: tuple[Command, ...] = (
    (
        "type-create",
        "register a returnable packaging type and its fleet",
        ("--code", _REQ),
        ("--kind", {"required": True, "choices": specs.RETURNABLE_KINDS}),
        ("--deposit-cents", {"type": int, "default": 0}),
        ("--owned", {"type": int, "default": 0}),
        ("--notes", _EMPTY),
    ),
    (
        "type-list",
        "list returnable types with units out",
        ("--kind", {"choices": specs.RETURNABLE_KINDS}),
    ),
    ("type-show", "show one type with its movements", "code"),
    (
        "move",
        "move units out, back, lost or scrapped within the fleet",
        ("--code", _REQ),
        ("--type", _REQ),
        ("--movement", {"required": True, "choices": specs.RETURNABLE_MOVEMENTS}),
        ("--quantity", {"required": True, "type": int}),
        ("--customer", _EMPTY),
        ("--moved-on", _EMPTY),
        ("--notes", _EMPTY),
    ),
    ("report", "fleet position and deposit owed"),
)


def _returnable_report(s: Store, c: Config, a: argparse.Namespace) -> tuple[Any, int]:
    report = returnables.report(s)
    return report, 1 if report["low_return"] or report["lost"] else 0


_RETURNABLE_ACTIONS: Actions = {
    "type-create": lambda s, c, a: ok(
        returnables.create_type(
            s,
            c.actor,
            a.code,
            a.kind,
            deposit_cents=a.deposit_cents,
            owned=a.owned,
            notes=a.notes,
        )
    ),
    "type-list": lambda s, c, a: ok({"types": returnables.list_types(s, a.kind)}),
    "type-show": lambda s, c, a: ok(returnables.get_type(s, a.code)),
    "move": lambda s, c, a: ok(
        returnables.record_movement(
            s,
            c.actor,
            a.code,
            a.type,
            a.movement,
            a.quantity,
            customer_code=a.customer,
            moved_on=a.moved_on or None,
            notes=a.notes,
        )
    ),
    "report": _returnable_report,
}

# Every customer-facing group in this module, in help order.
_GROUPS = (
    (
        "consignment",
        "consignment stock at customer sites",
        "consignment_command",
        _CONSIGNMENT_COMMANDS,
        _CONSIGNMENT_ACTIONS,
    ),
    ("surcharge", "metal surcharge", "surcharge_command", _SURCHARGE_COMMANDS, _SURCHARGE_ACTIONS),
    (
        "freight",
        "carriers and freight bookings",
        "freight_command",
        _FREIGHT_COMMANDS,
        _FREIGHT_ACTIONS,
    ),
    (
        "returnables",
        "returnable packaging on deposit",
        "returnables_command",
        _RETURNABLE_COMMANDS,
        _RETURNABLE_ACTIONS,
    ),
)


def register(sub: argparse._SubParsersAction) -> dict[str, Any]:  # type: ignore[type-arg]
    """Register every customer-site group in this module."""
    handlers: dict[str, Any] = {}
    for group, help_text, dest, commands, actions in _GROUPS:
        handlers.update(group_register(group, help_text, dest, commands, actions)(sub))
    return handlers
