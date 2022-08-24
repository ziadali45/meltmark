import pytest

from meltmark import energy, heats, treatment_cycles
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, schedule_cycle, seed_treatment


def test_meter_readings_are_monotonic(foundry: Store) -> None:
    first = energy.record_meter(
        foundry, ACTOR, "furnace", "F1", 1_000_000, at="2026-12-25T08:00:00+00:00"
    )
    assert first["delta_milli_kwh"] is None
    second = energy.record_meter(
        foundry, ACTOR, "furnace", "F1", 1_450_500, at="2026-12-25T16:00:00+00:00"
    )
    assert second["delta_milli_kwh"] == 450_500
    with pytest.raises(ConflictError, match="below previous"):
        energy.record_meter(
            foundry, ACTOR, "furnace", "F1", 1_400_000, at="2026-12-25T17:00:00+00:00"
        )
    assert len(energy.list_meters(foundry, asset_code="F1")) == 2


def test_heat_energy_cost_is_exact(foundry: Store) -> None:
    with pytest.raises(ConflictError, match="no energy yet"):
        energy.record_energy(foundry, ACTOR, "heat", "H-1", 450_500, 12)
    heats.transition(foundry, ACTOR, "H-1", "melted")
    entry = energy.record_energy(
        foundry, ACTOR, "heat", "H-1", 450_500, 12, at="2026-12-25T12:00:00+00:00"
    )
    assert entry["asset_code"] == "F1"
    # 450.5 kWh at 12 cents = 5406 cents exactly.
    assert entry["cost_cents"] == 5_406
    assert entry["cost_remainder_milli_cents"] == 0
    odd = energy.record_energy(foundry, ACTOR, "heat", "H-1", 1, 12)
    assert (odd["cost_cents"], odd["cost_remainder_milli_cents"]) == (0, 12)
    assert [e["heat_code"] for e in energy.list_energy(foundry, "heat")] == ["H-1", "H-1"]


def test_per_tonne_and_order_allocation(poured: Store) -> None:
    energy.record_energy(poured, ACTOR, "heat", "H-1", 400_000, 10, at="2026-12-25T12:00:00+00:00")
    energy.record_energy(poured, ACTOR, "heat", "H-1", 100_000, 10, at="2026-12-25T13:00:00+00:00")
    report = energy.per_tonne(poured, "2026-12-25T00:00:00+00:00", "2026-12-26T00:00:00+00:00")
    row = report["by_alloy"][0]
    assert row["alloy_code"] == "GJL250"
    assert row["charge_g"] == 800_000  # counted once despite two entries
    assert row["milli_kwh_per_tonne"] == 625_000  # 500 kWh over 0.8 t
    assert row["cost_cents"] == 5_000
    allocation = energy.allocation_by_order(poured)
    assert allocation["orders"] == [
        {
            "order_code": "ORD-1",
            "milli_kwh": 500_000,
            "cost_cents": 5_000,
            "cost_remainder_milli_cents": 0,
        }
    ]
    assert allocation["unallocated"] == {"milli_kwh": 0, "cost_milli_cents": 0}


def test_unallocated_heat_energy_is_reported(foundry: Store) -> None:
    heats.transition(foundry, ACTOR, "H-1", "melted")
    energy.record_energy(foundry, ACTOR, "heat", "H-1", 10_000, 10)
    allocation = energy.allocation_by_order(foundry)
    assert allocation["orders"] == []
    assert allocation["unallocated"] == {"milli_kwh": 10_000, "cost_milli_cents": 100_000}


def test_cycle_energy_allocates_to_lot_order(store: Store) -> None:
    seed_treatment(store)
    schedule_cycle(store)
    with pytest.raises(ConflictError, match="no energy yet"):
        energy.record_energy(store, ACTOR, "cycle", "TC-1", 80_000, 10)
    treatment_cycles.start_cycle(store, ACTOR, "TC-1", at="2026-12-26T08:00:00+00:00")
    entry = energy.record_energy(store, ACTOR, "cycle", "TC-1", 80_000, 10)
    assert entry["asset_code"] == "OVEN-1"
    assert entry["cost_cents"] == 800
    allocation = energy.allocation_by_order(store)
    assert allocation["orders"][0]["order_code"] == "ORD-1"
    assert allocation["orders"][0]["milli_kwh"] == 80_000
