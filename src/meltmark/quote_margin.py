"""Quote-versus-actual margin for accepted quotations.

Estimated cost is the rate-card build-up. Actual cost is what production
really spent on the orders the quotation created: charge material from
the heats their molds were allocated to (split by mold mass, largest
remainder), energy allocated to those orders, and finishing labour from
route-step minutes at the card's labour rate. Revenue is invoiced net
where invoices exist, else shipped value, else the quoted price — the
basis is reported so the margin is never read as more final than it is."""

from typing import Any

from meltmark import energy, molds, quotations, quote_costing
from meltmark.errors import ConflictError
from meltmark.store import Store
from meltmark.units import split_largest_remainder


def _material_actual_mc(store: Store, order_codes: set[str]) -> dict[str, int]:
    """Charge cost in milli-cents per order, split from each heat across
    the orders whose molds drew on it, weighted by required mold mass."""
    weights = molds.heat_order_weights(store)
    actual: dict[str, int] = {}
    for heat in store.rows(
        "SELECT heat_id, SUM(mass_g * cost_cents_per_kg) AS cost_mc "
        "FROM charge_lines GROUP BY heat_id"
    ):
        shares = weights.get(int(heat["heat_id"]), [])
        if not shares:
            continue
        parts = split_largest_remainder(int(heat["cost_mc"]), [weight for _, weight in shares])
        for (order_code, _), part in zip(shares, parts, strict=True):
            if order_code in order_codes:
                actual[order_code] = actual.get(order_code, 0) + part
    return actual


def _labour_minutes(store: Store, order_codes: set[str]) -> dict[str, int]:
    rows = store.rows(
        "SELECT o.code AS order_code, COALESCE(SUM(rs.duration_minutes), 0) AS minutes "
        "FROM orders o JOIN lots l ON l.order_id = o.id "
        "JOIN route_steps rs ON rs.lot_id = l.id AND rs.status = 'completed' "
        "GROUP BY o.code"
    )
    return {
        row["order_code"]: int(row["minutes"]) for row in rows if row["order_code"] in order_codes
    }


def _revenue(store: Store, order_id: int, quoted_cents: int) -> tuple[int, str]:
    invoiced = store.aggregate(
        "SELECT COALESCE(SUM(il.amount_cents), 0) AS cents FROM invoice_lines il "
        "JOIN invoices i ON i.id = il.invoice_id "
        "JOIN shipment_lines sl ON sl.id = il.shipment_line_id "
        "WHERE sl.order_id = ? AND i.status != 'void'",
        (order_id,),
    )["cents"]
    if int(invoiced):
        return int(invoiced), "invoiced"
    shipped = store.aggregate(
        "SELECT COALESCE(SUM(sl.quantity * o.unit_price_cents), 0) AS cents "
        "FROM shipment_lines sl JOIN shipments s ON s.id = sl.shipment_id "
        "JOIN orders o ON o.id = sl.order_id "
        "WHERE sl.order_id = ? AND s.status != 'cancelled'",
        (order_id,),
    )["cents"]
    if int(shipped):
        return int(shipped), "shipped"
    return quoted_cents, "quoted"


def quote_vs_actual(store: Store, code: str) -> dict[str, Any]:
    quote = quotations.get_quotation(store, code)
    if quote["status"] != "accepted":
        raise ConflictError(
            f"quotation {quote['code']} is {quote['status']}; margin needs an accepted quote"
        )
    build = quote_costing.cost_build_up(store, code)
    order_codes = {line["order_code"] for line in quote["lines"] if line["order_code"]}
    material_mc = _material_actual_mc(store, order_codes)
    labour = _labour_minutes(store, order_codes)
    energy_by_order = {
        row["order_code"]: int(row["cost_cents"])
        for row in energy.allocation_by_order(store)["orders"]
    }
    card = store.one_or_raise(
        "SELECT labour_cents_per_minute FROM rate_cards WHERE id = ?",
        (quote["rate_card_id"],),
        "rate card",
        str(quote["rate_card_code"]),
    )
    lines = []
    for quote_line, cost_line in zip(quote["lines"], build["lines"], strict=True):
        order_code = quote_line["order_code"]
        material_cents = material_mc.get(order_code, 0) // 1000
        energy_cents = energy_by_order.get(order_code, 0)
        labour_cents = labour.get(order_code, 0) * int(card["labour_cents_per_minute"])
        actual = material_cents + energy_cents + labour_cents
        revenue, basis = _revenue(store, int(quote_line["order_id"]), int(cost_line["price_cents"]))
        lines.append(
            {
                "line_no": quote_line["line_no"],
                "order_code": order_code,
                "estimated_cost_cents": cost_line["cost_cents"],
                "actual_material_cents": material_cents,
                "actual_energy_cents": energy_cents,
                "actual_labour_cents": labour_cents,
                "actual_cost_cents": actual,
                "cost_variance_cents": actual - int(cost_line["cost_cents"]),
                "revenue_cents": revenue,
                "revenue_basis": basis,
                "actual_margin_cents": revenue - actual,
            }
        )
    estimated = sum(int(line["estimated_cost_cents"]) for line in lines)
    actual_total = sum(int(line["actual_cost_cents"]) for line in lines)
    revenue_total = sum(int(line["revenue_cents"]) for line in lines)
    return {
        "quotation_code": quote["code"],
        "lines": lines,
        "estimated_cost_cents": estimated,
        "actual_cost_cents": actual_total,
        "cost_variance_cents": actual_total - estimated,
        "revenue_cents": revenue_total,
        "actual_margin_cents": revenue_total - actual_total,
        "actual_margin_bp": (
            (revenue_total - actual_total) * 10_000 // revenue_total if revenue_total else None
        ),
    }
