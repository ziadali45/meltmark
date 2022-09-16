"""Commercial commands: rate cards and quotations."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import quotations, quote_costing, quote_decisions, quote_margin, rate_cards, specs
from meltmark.cli_common import Handler
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp, parse_cents, parse_grams, parse_kwh


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    card = sub.add_parser("rate-card", help="cost rate cards for quotation pricing")
    card_sub = card.add_subparsers(dest="rate_card_command", required=True)
    cadd = card_sub.add_parser("add", help="add a rate card (USD/kg, kWh/kg, USD/kWh, USD/min)")
    cadd.add_argument("--code", required=True)
    cadd.add_argument("--name", required=True)
    cadd.add_argument("--material-per-kg", required=True)
    cadd.add_argument("--energy-kwh-per-kg", required=True)
    cadd.add_argument("--energy-price-per-kwh", required=True)
    cadd.add_argument("--labour-minutes-per-unit", required=True, type=int)
    cadd.add_argument("--labour-per-minute", required=True)
    cadd.add_argument("--overhead-pct", default="0")
    card_sub.add_parser("show", help="show one rate card").add_argument("code")
    clist = card_sub.add_parser("list", help="list rate cards with quotation counts")
    clist.add_argument("--status", choices=specs.RATE_CARD_STATUSES)
    card_sub.add_parser("retire", help="retire a rate card").add_argument("code")

    quote = sub.add_parser("quote", help="quotations to customers")
    quote_sub = quote.add_subparsers(dest="quote_command", required=True)
    qadd = quote_sub.add_parser("add", help="draft a quotation")
    qadd.add_argument("--code", required=True)
    qadd.add_argument("--customer", required=True)
    qadd.add_argument("--valid-until", required=True, help="YYYY-MM-DD")
    qadd.add_argument("--lead-time-days", required=True, type=int)
    qadd.add_argument("--rate-card")
    qadd.add_argument("--notes", default="")
    line = quote_sub.add_parser("line-add", help="add a priced line (kg, USD)")
    line.add_argument("code")
    line.add_argument("--part", required=True)
    line.add_argument("--alloy", required=True)
    line.add_argument("--tooling")
    line.add_argument("--revision", default="A")
    line.add_argument("--quantity", required=True, type=int)
    line.add_argument("--casting-weight-kg", required=True)
    line.add_argument("--unit-price", required=True)
    line.add_argument("--tooling-charge", default="0")
    line.add_argument("--lead-time-days", type=int)
    drop = quote_sub.add_parser("line-remove", help="remove a draft line, renumbering the rest")
    drop.add_argument("code")
    drop.add_argument("line_no", type=int)
    quote_sub.add_parser("show", help="show one quotation with lines").add_argument("code")
    qlist = quote_sub.add_parser("list", help="list quotations with totals")
    qlist.add_argument("--status", choices=specs.QUOTE_STATUSES)
    qlist.add_argument("--customer")
    quote_sub.add_parser("costing", help="cost build-up against the rate card").add_argument("code")
    quote_sub.add_parser("send", help="send a draft quotation").add_argument("code")
    accept = quote_sub.add_parser("accept", help="accept into confirmed orders")
    accept.add_argument("code")
    accept.add_argument("--order-prefix")
    accept.add_argument("--as-of", help="YYYY-MM-DD, defaults to today")
    reject = quote_sub.add_parser("reject", help="record a customer rejection")
    reject.add_argument("code")
    reject.add_argument("--reason", default="")
    expire = quote_sub.add_parser("expire", help="expire one sent quotation past validity")
    expire.add_argument("code")
    expire.add_argument("--as-of", help="YYYY-MM-DD, defaults to today")
    sweep = quote_sub.add_parser("expire-overdue", help="expire every sent quotation past validity")
    sweep.add_argument("--as-of", help="YYYY-MM-DD, defaults to today")
    quote_sub.add_parser("cancel", help="withdraw a quotation").add_argument("code")
    margin = quote_sub.add_parser("margin", help="quote-versus-actual margin for an accepted quote")
    margin.add_argument("code")
    return {"rate-card": _rate_card, "quote": _quote}


def _rate_card(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    if args.rate_card_command == "add":
        return (
            rate_cards.create_rate_card(
                store,
                config.actor,
                args.code,
                args.name,
                parse_cents(args.material_per_kg),
                parse_kwh(args.energy_kwh_per_kg),
                parse_cents(args.energy_price_per_kwh),
                args.labour_minutes_per_unit,
                parse_cents(args.labour_per_minute),
                overhead_bp=parse_bp(args.overhead_pct),
            ),
            0,
        )
    if args.rate_card_command == "show":
        return rate_cards.get_rate_card(store, args.code), 0
    if args.rate_card_command == "list":
        return {"rate_cards": rate_cards.list_rate_cards(store, args.status)}, 0
    return rate_cards.retire_rate_card(store, config.actor, args.code), 0


def _quote(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    command = args.quote_command
    if command == "add":
        return (
            quotations.create_quotation(
                store,
                config.actor,
                args.code,
                args.customer,
                args.valid_until,
                args.lead_time_days,
                rate_card_code=args.rate_card,
                notes=args.notes,
            ),
            0,
        )
    if command == "line-add":
        return (
            quotations.add_line(
                store,
                config.actor,
                args.code,
                args.part,
                args.alloy,
                args.quantity,
                parse_grams(args.casting_weight_kg),
                parse_cents(args.unit_price),
                tooling_code=args.tooling,
                revision=args.revision,
                tooling_charge_cents=parse_cents(args.tooling_charge),
                lead_time_days=args.lead_time_days,
            ),
            0,
        )
    if command == "line-remove":
        return quotations.remove_line(store, config.actor, args.code, args.line_no), 0
    if command == "show":
        return quotations.get_quotation(store, args.code), 0
    if command == "list":
        return {"quotations": quotations.list_quotations(store, args.status, args.customer)}, 0
    if command == "costing":
        return quote_costing.cost_build_up(store, args.code), 0
    if command == "send":
        return quote_decisions.send_quotation(store, config.actor, args.code), 0
    if command == "accept":
        return (
            quote_decisions.accept_quotation(
                store, config.actor, args.code, order_prefix=args.order_prefix, as_of=args.as_of
            ),
            0,
        )
    if command == "reject":
        return quote_decisions.reject_quotation(store, config.actor, args.code, args.reason), 0
    if command == "expire":
        return quote_decisions.expire_quotation(store, config.actor, args.code, args.as_of), 0
    if command == "expire-overdue":
        return quote_decisions.expire_overdue(store, config.actor, args.as_of), 0
    if command == "margin":
        return quote_margin.quote_vs_actual(store, args.code), 0
    return quote_decisions.cancel_quotation(store, config.actor, args.code), 0
