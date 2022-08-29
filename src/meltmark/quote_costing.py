"""Quotation cost build-up from a rate card, in exact integer cents.

Per line, material, energy and labour are computed in micro-cents so no
component is rounded before the total exists: material is grams times
cents-per-kg (milli-cents), energy is grams times milli-kWh-per-kg times
cents-per-kWh (the gram and milli scalings cancel), labour is minutes
times cents-per-minute.
Overhead is basis points of the subtotal, rounded half up. The line cost
in whole cents is then split back across the four components with
largest-remainder allocation, so the components always sum to the total
the margin is judged on. Tooling is amortised per unit the same way."""

from typing import Any

from meltmark import quotations, rate_cards
from meltmark.errors import ConflictError
from meltmark.store import Store
from meltmark.units import bp_amount, split_largest_remainder

_COMPONENTS = ("material", "energy", "labour", "overhead")


def _line_cost(line: dict[str, Any], card: dict[str, Any]) -> dict[str, Any]:
    quantity = int(line["quantity"])
    mass_g = quantity * int(line["casting_weight_g"])
    material_micro = mass_g * int(card["material_cents_per_kg"]) * 1_000
    # grams -> kg and milli-kWh -> kWh cancel the micro-cent scaling.
    energy_micro = mass_g * int(card["energy_milli_kwh_per_kg"]) * int(card["energy_cents_per_kwh"])
    labour_micro = (
        quantity
        * int(card["labour_minutes_per_unit"])
        * int(card["labour_cents_per_minute"])
        * 1_000_000
    )
    subtotal_micro = material_micro + energy_micro + labour_micro
    subtotal_cents = (subtotal_micro + 500_000) // 1_000_000
    overhead_cents = bp_amount(subtotal_cents, int(card["overhead_bp"]))
    total_cents = subtotal_cents + overhead_cents
    weights = [material_micro, energy_micro, labour_micro, overhead_cents * 1_000_000]
    if total_cents and not any(weights):
        parts = [total_cents, 0, 0, 0]
    elif total_cents:
        parts = split_largest_remainder(total_cents, weights)
    else:
        parts = [0, 0, 0, 0]
    tooling = int(line["tooling_charge_cents"])
    per_unit_tooling = split_largest_remainder(tooling, [1] * quantity) if tooling else [0]
    price_cents = quantity * int(line["unit_price_cents"]) + tooling
    margin_cents = price_cents - total_cents - tooling
    return {
        "line_no": line["line_no"],
        "part_number": line["part_number"],
        "quantity": quantity,
        "components_cents": dict(zip(_COMPONENTS, parts, strict=True)),
        "cost_cents": total_cents,
        "tooling_charge_cents": tooling,
        "tooling_per_unit_cents": per_unit_tooling[0],
        "tooling_last_unit_cents": per_unit_tooling[-1],
        "price_cents": price_cents,
        "margin_cents": margin_cents,
        "margin_bp": margin_cents * 10_000 // price_cents if price_cents else None,
    }


def cost_build_up(store: Store, code: str) -> dict[str, Any]:
    """Cost every line of a quotation against its rate card. A quotation
    without a card has no build-up; that is reported, not invented."""
    quote = quotations.get_quotation(store, code)
    if not quote["rate_card_code"]:
        raise ConflictError(f"quotation {quote['code']} has no rate card to cost against")
    card = rate_cards.get_rate_card(store, quote["rate_card_code"])
    lines = [_line_cost(line, card) for line in quote["lines"]]
    totals = {
        name: sum(int(line["components_cents"][name]) for line in lines) for name in _COMPONENTS
    }
    cost = sum(int(line["cost_cents"]) for line in lines)
    price = sum(int(line["price_cents"]) for line in lines)
    tooling = sum(int(line["tooling_charge_cents"]) for line in lines)
    margin = price - cost - tooling
    return {
        "quotation_code": quote["code"],
        "rate_card_code": card["code"],
        "status": quote["status"],
        "lines": lines,
        "components_cents": totals,
        "cost_cents": cost,
        "tooling_charge_cents": tooling,
        "price_cents": price,
        "margin_cents": margin,
        "margin_bp": margin * 10_000 // price if price else None,
    }
