"""Commercial commands: rate cards and quotations."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import cli_common as cc
from meltmark import (
    quotations,
    quote_conversion,
    quote_costing,
    quote_decisions,
    quote_margin,
    rate_cards,
    specs,
)
from meltmark.cli_common import Action, Handlers, SubParsers, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store
from meltmark.units import parse_bp, parse_cents, parse_grams, parse_kwh

_R = cc.REQUIRED
_E = cc.EMPTY_DEFAULT
_INT_R = {"required": True, "type": int}
_AS_OF = {"help": "YYYY-MM-DD, defaults to today"}


def register(
    sub: SubParsers,
) -> Handlers:
    card = group_subparsers(
        sub, "rate-card", "cost rate cards for quotation pricing", "rate_card_command"
    )
    add_command(
        card, "add", "add a rate card (USD/kg, kWh/kg, USD/kWh, USD/min)",
        ("--code", _R), ("--name", _R), ("--material-per-kg", _R),
        ("--energy-kwh-per-kg", _R), ("--energy-price-per-kwh", _R),
        ("--labour-minutes-per-unit", _INT_R), ("--labour-per-minute", _R),
        ("--overhead-pct", {"default": "0"}),
    )  # fmt: skip
    add_command(card, "show", "show one rate card", "code")
    add_command(
        card, "list", "list rate cards with quotation counts",
        ("--status", {"choices": specs.RATE_CARD_STATUSES}),
    )  # fmt: skip
    add_command(card, "retire", "retire a rate card", "code")
    quote = group_subparsers(sub, "quote", "quotations to customers", "quote_command")
    add_command(
        quote, "add", "draft a quotation",
        ("--code", _R), ("--customer", _R),
        ("--valid-until", {**_R, "help": "YYYY-MM-DD"}),
        ("--lead-time-days", _INT_R), "--rate-card", ("--notes", _E),
    )  # fmt: skip
    add_command(
        quote, "line-add", "add a priced line (kg, USD)", "code",
        ("--part", _R), ("--alloy", _R), "--tooling",
        ("--revision", {"default": "A"}), ("--quantity", _INT_R),
        ("--casting-weight-kg", _R), ("--unit-price", _R),
        ("--tooling-charge", {"default": "0"}),
        ("--lead-time-days", {"type": int}),
    )  # fmt: skip
    add_command(
        quote, "line-remove", "remove a draft line, renumbering the rest",
        "code", ("line_no", {"type": int}),
    )  # fmt: skip
    add_command(quote, "show", "show one quotation with lines", "code")
    add_command(
        quote, "list", "list quotations with totals",
        ("--status", {"choices": specs.QUOTE_STATUSES}), "--customer",
    )  # fmt: skip
    add_command(quote, "costing", "cost build-up against the rate card", "code")
    add_command(quote, "send", "send a draft quotation", "code")
    add_command(
        quote, "accept", "accept into confirmed orders", "code",
        "--order-prefix", ("--as-of", _AS_OF),
    )  # fmt: skip
    add_command(
        quote, "reject", "record a customer rejection", "code", ("--reason", _E)
    )  # fmt: skip
    add_command(
        quote, "expire", "expire one sent quotation past validity", "code",
        ("--as-of", _AS_OF),
    )  # fmt: skip
    add_command(
        quote, "expire-overdue", "expire every sent quotation past validity",
        ("--as-of", _AS_OF),
    )  # fmt: skip
    add_command(quote, "cancel", "withdraw a quotation", "code")
    add_command(
        quote, "margin", "quote-versus-actual margin for an accepted quote", "code"
    )  # fmt: skip
    add_command(quote, "conversion", "quotation win rate by customer", "--as-of")
    return {"rate-card": _rate_card, "quote": _quote}


def _rate_card(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _CARD[args.rate_card_command](store, config, args)


def _quote(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _QUOTE[args.quote_command](store, config, args)


_CARD: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        rate_cards.create_rate_card(
            s,
            c.actor,
            a.code,
            a.name,
            parse_cents(a.material_per_kg),
            parse_kwh(a.energy_kwh_per_kg),
            parse_cents(a.energy_price_per_kwh),
            a.labour_minutes_per_unit,
            parse_cents(a.labour_per_minute),
            overhead_bp=parse_bp(a.overhead_pct),
        )
    ),
    "show": lambda s, c, a: ok(rate_cards.get_rate_card(s, a.code)),
    "list": lambda s, c, a: ok({"rate_cards": rate_cards.list_rate_cards(s, a.status)}),
    "retire": lambda s, c, a: ok(rate_cards.retire_rate_card(s, c.actor, a.code)),
}

_QUOTE: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        quotations.create_quotation(
            s,
            c.actor,
            a.code,
            a.customer,
            a.valid_until,
            a.lead_time_days,
            rate_card_code=a.rate_card,
            notes=a.notes,
        )
    ),
    "line-add": lambda s, c, a: ok(
        quotations.add_line(
            s,
            c.actor,
            a.code,
            a.part,
            a.alloy,
            a.quantity,
            parse_grams(a.casting_weight_kg),
            parse_cents(a.unit_price),
            tooling_code=a.tooling,
            revision=a.revision,
            tooling_charge_cents=parse_cents(a.tooling_charge),
            lead_time_days=a.lead_time_days,
        )
    ),
    "line-remove": lambda s, c, a: ok(quotations.remove_line(s, c.actor, a.code, a.line_no)),
    "show": lambda s, c, a: ok(quotations.get_quotation(s, a.code)),
    "list": lambda s, c, a: ok({"quotations": quotations.list_quotations(s, a.status, a.customer)}),
    "costing": lambda s, c, a: ok(quote_costing.cost_build_up(s, a.code)),
    "send": lambda s, c, a: ok(quote_decisions.send_quotation(s, c.actor, a.code)),
    "accept": lambda s, c, a: ok(
        quote_decisions.accept_quotation(
            s, c.actor, a.code, order_prefix=a.order_prefix, as_of=a.as_of
        )
    ),
    "reject": lambda s, c, a: ok(quote_decisions.reject_quotation(s, c.actor, a.code, a.reason)),
    "expire": lambda s, c, a: ok(quote_decisions.expire_quotation(s, c.actor, a.code, a.as_of)),
    "expire-overdue": lambda s, c, a: ok(quote_decisions.expire_overdue(s, c.actor, a.as_of)),
    "margin": lambda s, c, a: ok(quote_margin.quote_vs_actual(s, a.code)),
    "cancel": lambda s, c, a: ok(quote_decisions.cancel_quotation(s, c.actor, a.code)),
    "conversion": lambda s, c, a: ok(quote_conversion.quote_conversion(s, as_of=a.as_of)),
}
