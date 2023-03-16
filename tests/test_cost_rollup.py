import pytest

from meltmark import cost_rollup, crew, energy, lots, pattern_shop, standard_costs
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_poured_mold


def _costed_order(store: Store) -> None:
    seed_poured_mold(store)
    lots.shakeout_lot(store, ACTOR, "LOT-1", "M-1", 3, quantity_scrap=1, scrap_reason="porosity")
    standard_costs.set_cost_rates(store, ACTOR, "CR-1", lab_reading_cents=2_500, overhead_bp=1_000)
    standard_costs.create_standard_cost(
        store,
        ACTOR,
        "SC-9",
        "PH-100",
        material_cents=2_000,
        sand_cents=100,
        lab_cents=50,
        labour_cents=800,
        energy_cents=400,
        tooling_cents=50,
        overhead_bp=1_000,
        alloy_code="GJL250",
    )
    pattern_shop.set_profile(
        store, ACTOR, "PAT-1", purchase_cost_cents=40_000, expected_castings=4_000
    )
    energy.record_energy(store, ACTOR, "heat", "H-1", 500_000, price_cents_per_kwh=20)
    crew.create_employee(store, ACTOR, "E-1", "Sam Melter", "melter", 50)
    crew.book_labour(store, ACTOR, "LB-1", "E-1", "order", "ORD-1", 60, "2026-12-20")


def test_order_cost_components_margin_and_variance(store: Store) -> None:
    _costed_order(store)
    costed = cost_rollup.order_cost(store, "ORD-1")
    # Charge: 800 kg at 55c/kg allocated wholly to the only mold.
    assert costed["material_mc"] == 44_000_000
    assert costed["energy_mc"] == 10_000_000
    assert costed["labour_mc"] == 3_000_000
    assert costed["tooling_mc"] == 30_000
    assert costed["sand_mc"] == 0
    assert costed["lab_mc"] == 0
    assert costed["component_total_mc"] == 57_030_000
    assert costed["overhead_mc"] == 5_703_000
    assert costed["total_cents"] == 62_733
    assert costed["good_qty"] == 3
    assert costed["scrap_qty"] == 1
    assert costed["scrap_burden_mc"] == costed["total_mc"] // 4
    assert costed["revenue_cents"] == 183_960
    assert costed["margin_mc"] == 183_960_000 - costed["total_mc"]
    assert costed["standard_total_mc"] == 3_740_000 * 3
    assert costed["variance_mc"] == costed["total_mc"] - 3_740_000 * 3
    assert costed["cost_per_good_casting_mc"] == costed["total_mc"] // 3


def test_lot_cost_and_margin_reports(store: Store) -> None:
    _costed_order(store)
    lot = cost_rollup.lot_cost(store, "LOT-1")
    assert lot["allocated_total_mc"] == lot["order_total_mc"]
    assert lot["allocation_basis"] == "good_castings_share_of_order"
    by_customer = cost_rollup.margin_report(store, "customer")
    assert by_customer["groups"][0]["group"] == "ACME"
    assert by_customer["groups"][0]["orders"] == 1
    by_alloy = cost_rollup.margin_report(store, "alloy")
    assert by_alloy["groups"][0]["group"] == "GJL250"
    by_part = cost_rollup.margin_report(store, "part")
    assert by_part["groups"][0]["group"] == "PH-100"
    with pytest.raises(ValidationError, match="group by must be"):
        cost_rollup.margin_report(store, "supplier")
    variance = cost_rollup.variance_report(store)
    assert variance["order_count"] == 1
    assert variance["orders"][0]["order_code"] == "ORD-1"
