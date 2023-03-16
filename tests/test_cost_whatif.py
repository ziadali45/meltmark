"""Cost what-if scenarios over the order roll-up."""

import pytest

from meltmark import cost_whatif, lots, standard_costs
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_poured_mold


def _order(store: Store) -> None:
    seed_poured_mold(store)
    lots.shakeout_lot(store, ACTOR, "LOT-1", "M-1", 3, quantity_scrap=1, scrap_reason="porosity")
    standard_costs.set_cost_rates(store, ACTOR, "CR-1", lab_reading_cents=2_500, overhead_bp=1_000)


def test_scenario_scales_component_and_margin(store: Store) -> None:
    _order(store)
    base = cost_whatif.scenario(store, "ORD-1", {})
    assert base["total_delta_mc"] == 0
    assert base["material_mc"] == 44_000_000
    raised = cost_whatif.scenario(store, "ORD-1", {"material_mc": 1000})
    assert raised["material_mc"] == 48_400_000
    # +4,400,000 component, +10% overhead on the increase.
    assert raised["total_delta_mc"] == 4_840_000
    assert raised["margin_delta_mc"] == -4_840_000
    assert raised["break_even_unit_price_cents"] > 0


def test_sensitivity_ranks_material_first(store: Store) -> None:
    _order(store)
    report = cost_whatif.sensitivity(store, "ORD-1", step_bp=500)
    assert report["components"][0]["component"] == "material_mc"
    deltas = [row["total_delta_mc"] for row in report["components"]]
    assert deltas == sorted(deltas, reverse=True)


def test_scenario_multiple_components_and_discount(store: Store) -> None:
    _order(store)
    base = cost_whatif.scenario(store, "ORD-1", {})
    discounted = cost_whatif.scenario(store, "ORD-1", {"material_mc": -1000})
    assert discounted["material_mc"] == 39_600_000
    assert discounted["total_delta_mc"] == -4_840_000
    assert discounted["margin_delta_mc"] == 4_840_000
    assert discounted["total_mc"] == base["total_mc"] - 4_840_000
    combined = cost_whatif.scenario(store, "ORD-1", {"material_mc": 1000, "energy_mc": 1000})
    single = cost_whatif.scenario(store, "ORD-1", {"energy_mc": 1000})
    assert combined["total_delta_mc"] == 4_840_000 + single["total_delta_mc"]
    assert combined["margin_mc"] == base["margin_mc"] - combined["total_delta_mc"]


def test_sensitivity_step_scales_deltas(store: Store) -> None:
    _order(store)
    small = cost_whatif.sensitivity(store, "ORD-1", step_bp=500)
    large = cost_whatif.sensitivity(store, "ORD-1", step_bp=1000)
    assert large["step_bp"] == 1000
    assert small["components"][0]["component"] == "material_mc"
    assert large["components"][0]["component"] == "material_mc"
    assert large["components"][0]["total_delta_mc"] == (
        2 * small["components"][0]["total_delta_mc"]
    )
    names = [row["component"] for row in large["components"]]
    assert "material_mc" in names
    assert len(names) == len(set(names))


def test_scenario_validation(store: Store) -> None:
    _order(store)
    with pytest.raises(ValidationError):
        cost_whatif.scenario(store, "ORD-1", {"bogus_mc": 100})
    with pytest.raises(ValidationError):
        cost_whatif.scenario(store, "ORD-1", {"material_mc": -10_000})
    with pytest.raises(ValidationError):
        cost_whatif.sensitivity(store, "ORD-1", step_bp=0)
