import pytest

from meltmark import energy, heats
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR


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
