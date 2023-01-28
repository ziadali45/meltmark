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


def test_scenario_validation(store: Store) -> None:
    _order(store)
    with pytest.raises(ValidationError):
        cost_whatif.scenario(store, "ORD-1", {"bogus_mc": 100})
    with pytest.raises(ValidationError):
        cost_whatif.scenario(store, "ORD-1", {"material_mc": -10_000})
    with pytest.raises(ValidationError):
        cost_whatif.sensitivity(store, "ORD-1", step_bp=0)
