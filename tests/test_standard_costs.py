import pytest

from meltmark import standard_costs
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def test_standard_cost_total_with_overhead(store: Store) -> None:
    seed_foundry(store)
    standard = standard_costs.create_standard_cost(
        store,
        ACTOR,
        "SC-1",
        "PH-100",
        material_cents=1_800,
        sand_cents=120,
        lab_cents=60,
        labour_cents=900,
        energy_cents=450,
        tooling_cents=70,
        overhead_bp=1_000,
        alloy_code="GJL250",
    )
    assert standard["component_total_cents"] == 3_400
    assert standard["overhead_cents"] == 340
    assert standard["standard_total_cents"] == 3_740
    assert standard["alloy_code"] == "GJL250"
    found = standard_costs.standard_for_part(store, "PH-100")
    assert found is not None and found["code"] == "SC-1"
    assert standard_costs.standard_for_part(store, "NOPE") is None
    with pytest.raises(ConflictError, match="already has active standard"):
        standard_costs.create_standard_cost(store, ACTOR, "SC-2", "PH-100", alloy_code="GJL250")
    with pytest.raises(ValidationError, match="overhead must be"):
        standard_costs.create_standard_cost(store, ACTOR, "SC-3", "PH-200", overhead_bp=20_000)
    standard_costs.retire_standard_cost(store, ACTOR, "SC-1")
    assert standard_costs.list_standard_costs(store, status="active") == []
    replacement = standard_costs.create_standard_cost(
        store, ACTOR, "SC-2", "PH-100", material_cents=1_900, alloy_code="GJL250"
    )
    assert replacement["standard_total_cents"] == 1_900


def test_cost_rates_replace_previous(store: Store) -> None:
    assert standard_costs.active_cost_rates(store)["lab_reading_cents"] == 0
    standard_costs.set_cost_rates(store, ACTOR, "CR-1", lab_reading_cents=2_500, overhead_bp=800)
    rates = standard_costs.set_cost_rates(
        store, ACTOR, "CR-2", lab_reading_cents=3_000, overhead_bp=900
    )
    assert rates["code"] == "CR-2"
    assert rates["lab_reading_cents"] == 3_000
    assert standard_costs.active_cost_rates(store)["overhead_bp"] == 900
