"""Core-shop capacity: yield-adjusted effective capacity, unproven
machines, demand cover and order-implied core demand."""

import pytest

from meltmark import core_capacity, core_shop
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR


def _machines(store: Store) -> None:
    core_shop.create_machine(store, ACTOR, "CM-1", "Cold box 1", "cold_box", 100)
    core_shop.create_machine(store, ACTOR, "CM-2", "Hot box 1", "hot_box", 50)
    # CM-1 history: 900 good, 100 scrap -> 90% yield.
    core_shop.record_production(
        store,
        ACTOR,
        "CP-1",
        "PH-100",
        900,
        "2027-01-10",
        quantity_scrap=100,
        machine_code="CM-1",
    )


def test_yield_adjusted_capacity(store: Store) -> None:
    _machines(store)
    machines = {m["code"]: m for m in core_capacity.machine_capacity(store, shift_hours=8)}
    assert machines["CM-1"]["yield_bp"] == 9000
    assert machines["CM-1"]["rated_per_shift"] == 800
    assert machines["CM-1"]["effective_per_shift"] == 720
    assert machines["CM-1"]["unproven"] is False
    assert machines["CM-2"]["yield_bp"] is None
    assert machines["CM-2"]["effective_per_shift"] == 400
    assert machines["CM-2"]["unproven"] is True


def test_capacity_plan_cover(store: Store) -> None:
    _machines(store)
    plan = core_capacity.capacity_plan(store, 1000, shift_hours=8)
    assert plan["total_effective_capacity"] == 1120
    assert plan["meets_demand"] is True
    assert plan["machines_needed"] == 2
    assert plan["unproven_machines"] == ["CM-2"]
    short = core_capacity.capacity_plan(store, 2000, shift_hours=8)
    assert short["meets_demand"] is False
    assert short["shortfall_cores"] == 880
    assert short["machines_needed"] is None
    two_shifts = core_capacity.capacity_plan(store, 2000, shift_hours=8, shifts=2)
    assert two_shifts["meets_demand"] is True


def test_maintenance_machine_excluded(store: Store) -> None:
    _machines(store)
    core_shop.set_machine_status(store, ACTOR, "CM-2", "maintenance")
    plan = core_capacity.capacity_plan(store, 700, shift_hours=8)
    assert plan["available_machines"] == 1
    assert plan["total_effective_capacity"] == 720


def test_demand_from_orders(foundry: Store) -> None:
    # Seed order: 40 castings of PH-100 confirmed, no cores on hand.
    demand = core_capacity.demand_from_orders(foundry, cores_per_casting=2)
    assert demand["parts"] == [
        {
            "part_number": "PH-100",
            "castings": 40,
            "cores_needed": 80,
            "cores_on_hand": 0,
            "cores_to_make": 80,
        }
    ]
    assert demand["total_cores_to_make"] == 80
    with pytest.raises(ValidationError, match="cores per casting"):
        core_capacity.demand_from_orders(foundry, cores_per_casting=0)
