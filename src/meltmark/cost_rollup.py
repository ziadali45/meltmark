"""Full cost roll-up per order and lot: material, sand, lab, labour,
energy, tooling amortisation, overhead and scrap burden, in exact
milli-cents.

Heat-level costs (charge material, lab readings, heat energy, heat
labour) are allocated to an order by its molds' share of the heat's
allocated mold mass. The allocation fraction is exact (Fraction) and
each component rounds half up to whole milli-cents once.
"""

from fractions import Fraction
from typing import Any

from meltmark import lots, orders, standard_costs, tooling_life
from meltmark.errors import ValidationError
from meltmark.store import Store


def _round_mc(value: Fraction) -> int:
    return (value.numerator * 2 + value.denominator) // (2 * value.denominator)


def _heat_shares(store: Store, order_id: int) -> dict[int, Fraction]:
    rows = store.rows(
        "SELECT m.heat_id, "
        "SUM(CASE WHEN m.order_id = ? THEN "
        "m.cavities * m.casting_g + m.gating_g + m.riser_g ELSE 0 END) AS order_mass, "
        "SUM(m.cavities * m.casting_g + m.gating_g + m.riser_g) AS heat_mass "
        "FROM molds m WHERE m.heat_id IS NOT NULL GROUP BY m.heat_id "
        "HAVING order_mass > 0",
        (order_id,),
    )
    return {
        int(row["heat_id"]): Fraction(int(row["order_mass"]), int(row["heat_mass"])) for row in rows
    }


def _heat_component(
    store: Store,
    shares: dict[int, Fraction],
    sql: str,
    params: tuple[Any, ...] = (),
) -> int:
    if not shares:
        return 0
    total = Fraction(0)
    for row in store.rows(sql, params):
        share = shares.get(int(row["heat_id"]))
        if share is not None:
            total += Fraction(int(row["amount_mc"])) * share
    return _round_mc(total)


def _order_components(
    store: Store, order: dict[str, Any], rates: dict[str, Any]
) -> tuple[dict[str, int], int, int]:
    """Exact component costs plus good/scrap quantities for one order."""
    shares = _heat_shares(store, int(order["id"]))
    material_mc = _heat_component(
        store,
        shares,
        "SELECT heat_id, SUM(mass_g * cost_cents_per_kg) AS amount_mc "
        "FROM charge_lines GROUP BY heat_id",
    )
    lab_mc = _heat_component(
        store,
        shares,
        "SELECT heat_id, COUNT(*) * ? * 1000 AS amount_mc "
        "FROM spectrometer_readings GROUP BY heat_id",
        (int(rates["lab_reading_cents"]),),
    )
    heat_energy_mc = _heat_component(
        store,
        shares,
        "SELECT heat_id, SUM(milli_kwh * price_cents_per_kwh) AS amount_mc "
        "FROM energy_entries WHERE heat_id IS NOT NULL GROUP BY heat_id",
    )
    heat_labour_mc = _heat_component(
        store,
        shares,
        "SELECT heat_id, SUM(cost_milli_cents) AS amount_mc "
        "FROM labour_bookings WHERE heat_id IS NOT NULL GROUP BY heat_id",
    )
    direct = store.aggregate(
        "SELECT "
        "(SELECT COALESCE(SUM(c.cost_milli_cents), 0) FROM mold_sand_consumption c "
        "JOIN molds m ON m.id = c.mold_id WHERE m.order_id = ?) AS sand_mc, "
        "(SELECT COALESCE(SUM(cost_milli_cents), 0) FROM labour_bookings "
        "WHERE order_id = ? OR lot_id IN (SELECT id FROM lots WHERE order_id = ?)) "
        "AS labour_mc, "
        "(SELECT COALESCE(SUM(e.milli_kwh * e.price_cents_per_kwh), 0) "
        "FROM energy_entries e JOIN treatment_cycles t ON t.id = e.cycle_id "
        "JOIN lots l ON l.id = t.lot_id WHERE l.order_id = ?) AS cycle_energy_mc, "
        "(SELECT COALESCE(SUM(quantity_good), 0) FROM lots WHERE order_id = ?) "
        "AS good_qty, "
        "(SELECT COALESCE(SUM(quantity_scrap), 0) FROM lots WHERE order_id = ?) "
        "AS scrap_qty",
        (order["id"], order["id"], order["id"], order["id"], order["id"], order["id"]),
    )
    good_qty = int(direct["good_qty"])
    scrap_qty = int(direct["scrap_qty"])
    castings_basis = good_qty if good_qty else int(order["quantity"])
    tooling_mc = 0
    if order.get("tooling_code"):
        amortised = tooling_life.amortisation(store, order["tooling_code"])
        tooling_mc = int(amortised["cost_per_casting_milli_cents"]) * castings_basis
    components = {
        "material_mc": material_mc,
        "sand_mc": int(direct["sand_mc"]),
        "lab_mc": lab_mc,
        "labour_mc": int(direct["labour_mc"]) + heat_labour_mc,
        "energy_mc": heat_energy_mc + int(direct["cycle_energy_mc"]),
        "tooling_mc": tooling_mc,
    }
    return components, good_qty, scrap_qty


def order_cost(store: Store, order_code: str) -> dict[str, Any]:
    order = orders.get_order(store, order_code)
    rates = standard_costs.active_cost_rates(store)
    components, good_qty, scrap_qty = _order_components(store, order, rates)
    component_total = sum(components.values())
    overhead_mc = (component_total * int(rates["overhead_bp"]) + 5_000) // 10_000
    total_mc = component_total + overhead_mc
    revenue_cents = int(order["quantity"]) * int(order["unit_price_cents"])
    margin_mc = revenue_cents * 1000 - total_mc
    made_qty = good_qty + scrap_qty
    result: dict[str, Any] = {
        "order_code": order["code"],
        "customer_code": order["customer_code"],
        "alloy_code": order["alloy_code"],
        "part_number": order["part_number"],
        "quantity": order["quantity"],
        "good_qty": good_qty,
        "scrap_qty": scrap_qty,
        **components,
        "component_total_mc": component_total,
        "overhead_mc": overhead_mc,
        "overhead_bp": rates["overhead_bp"],
        "total_mc": total_mc,
        "total_cents": total_mc // 1000,
        "total_remainder_mc": total_mc % 1000,
        "cost_per_good_casting_mc": total_mc // good_qty if good_qty else None,
        "scrap_burden_mc": total_mc * scrap_qty // made_qty if made_qty else 0,
        "revenue_cents": revenue_cents,
        "margin_mc": margin_mc,
        "margin_bp": margin_mc * 10_000 // (revenue_cents * 1000) if revenue_cents else 0,
    }
    standard = standard_costs.standard_for_part(store, order["part_number"], int(order["alloy_id"]))
    if standard is not None and good_qty:
        standard_mc = int(standard["standard_total_cents"]) * 1000 * good_qty
        result["standard_code"] = standard["code"]
        result["standard_total_mc"] = standard_mc
        result["variance_mc"] = total_mc - standard_mc
        result["variance_bp"] = (
            (total_mc - standard_mc) * 10_000 // standard_mc if standard_mc else 0
        )
    return result


def lot_cost(store: Store, lot_code: str) -> dict[str, Any]:
    """Cost of one lot: its order's roll-up allocated by the lot's good
    castings share of the order, plus lot-direct labour and cycle
    energy already inside that roll-up. The allocation basis is stated
    so the number is never mistaken for a directly traced cost."""
    lot = lots.get_lot(store, lot_code)
    order = order_cost(store, lot["order_code"])
    good_qty = int(order["good_qty"])
    lot_good = int(lot["quantity_good"])
    share = Fraction(lot_good, good_qty) if good_qty else Fraction(0)
    allocated_mc = _round_mc(Fraction(int(order["total_mc"])) * share)
    return {
        "lot_code": lot["code"],
        "order_code": order["order_code"],
        "part_number": order["part_number"],
        "quantity_good": lot_good,
        "quantity_scrap": lot["quantity_scrap"],
        "allocation_basis": "good_castings_share_of_order",
        "allocated_total_mc": allocated_mc,
        "cost_per_good_casting_mc": allocated_mc // lot_good if lot_good else None,
        "order_total_mc": order["total_mc"],
    }


def margin_report(store: Store, group_by: str = "customer") -> dict[str, Any]:
    """Margin by customer, alloy or part across all orders, worst margin
    first. Grouping happens over per-order roll-ups so every order's
    allocation rules apply identically in the report."""
    if group_by not in ("customer", "alloy", "part"):
        raise ValidationError(f"group by must be customer, alloy or part, got {group_by!r}")
    key_field = {
        "customer": "customer_code",
        "alloy": "alloy_code",
        "part": "part_number",
    }[group_by]
    order_codes = [row["code"] for row in store.rows("SELECT code FROM orders ORDER BY code")]
    groups: dict[str, dict[str, Any]] = {}
    for order_code in order_codes:
        costed = order_cost(store, order_code)
        key = str(costed[key_field])
        group = groups.setdefault(
            key,
            {
                "group": key,
                "orders": 0,
                "revenue_cents": 0,
                "total_mc": 0,
                "good_qty": 0,
                "scrap_qty": 0,
            },
        )
        group["orders"] += 1
        group["revenue_cents"] += int(costed["revenue_cents"])
        group["total_mc"] += int(costed["total_mc"])
        group["good_qty"] += int(costed["good_qty"])
        group["scrap_qty"] += int(costed["scrap_qty"])
    rows = list(groups.values())
    for row in rows:
        revenue_mc = int(row["revenue_cents"]) * 1000
        row["margin_mc"] = revenue_mc - int(row["total_mc"])
        row["margin_bp"] = row["margin_mc"] * 10_000 // revenue_mc if revenue_mc else 0
    rows.sort(key=lambda row: (row["margin_bp"], row["group"]))
    return {"group_by": group_by, "groups": rows, "group_count": len(rows)}


def variance_report(store: Store) -> dict[str, Any]:
    """Standard-versus-actual variance for orders with both a standard
    and good castings, largest adverse variance first."""
    rows: list[dict[str, Any]] = []
    for row in store.rows("SELECT code FROM orders ORDER BY code"):
        costed = order_cost(store, row["code"])
        if "variance_mc" not in costed:
            continue
        rows.append(
            {
                "order_code": costed["order_code"],
                "part_number": costed["part_number"],
                "standard_code": costed["standard_code"],
                "good_qty": costed["good_qty"],
                "actual_total_mc": costed["total_mc"],
                "standard_total_mc": costed["standard_total_mc"],
                "variance_mc": costed["variance_mc"],
                "variance_bp": costed["variance_bp"],
            }
        )
    rows.sort(key=lambda row: (-int(row["variance_bp"]), row["order_code"]))
    return {"orders": rows, "order_count": len(rows)}
