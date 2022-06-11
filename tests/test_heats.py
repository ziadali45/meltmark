import pytest

from meltmark import alloys, furnaces, heats
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store


def seed(store: Store) -> None:
    alloys.create_alloy(store, "sam", "GJL250", "Grey iron", "iron")
    furnaces.create_furnace(store, "sam", "F1", "Induction 1", "induction", 1_000_000, 50)


def test_create_heat_requires_available_furnace_and_active_alloy(store: Store) -> None:
    seed(store)
    heat = heats.create_heat(store, "sam", "H-1", "F1", "GJL250")
    assert heat["status"] == "planned"
    assert heat["charge_mass_g"] == 0
    assert heat["allowed_transitions"] == ["melted", "cancelled"]
    with pytest.raises(ConflictError):
        heats.create_heat(store, "sam", "H-1", "F1", "GJL250")
    furnaces.set_status(store, "sam", "F1", "maintenance")
    with pytest.raises(ConflictError, match="maintenance"):
        heats.create_heat(store, "sam", "H-2", "F1", "GJL250")
    furnaces.set_status(store, "sam", "F1", "available")
    alloys.set_status(store, "sam", "GJL250", "retired")
    with pytest.raises(ConflictError, match="retired"):
        heats.create_heat(store, "sam", "H-2", "F1", "GJL250")


def test_list_heats_filters(store: Store) -> None:
    seed(store)
    heats.create_heat(store, "sam", "H-1", "F1", "GJL250")
    heats.create_heat(store, "sam", "H-2", "F1", "GJL250")
    assert [h["code"] for h in heats.list_heats(store)] == ["H-1", "H-2"]
    assert heats.list_heats(store, status="poured") == []
    assert len(heats.list_heats(store, alloy_code="gjl250")) == 2


def test_charge_mass_cost_and_capacity(store: Store) -> None:
    seed(store)
    heats.create_heat(store, "sam", "H-1", "F1", "GJL250")
    heats.add_charge(store, "sam", "H-1", "pig_iron", "Pig iron", 400_000, 55)
    heat = heats.add_charge(store, "sam", "H-1", "returns", "Own returns", 300_000, 20)
    assert heat["charge_mass_g"] == 700_000
    # 400 kg * 55c + 300 kg * 20c = 28000c exactly.
    assert heat["charge_cost_cents"] == 28_000
    assert heat["charge_cost_remainder_milli_cents"] == 0
    assert heat["capacity_used_bp"] == 7_000
    with pytest.raises(ConflictError, match="over furnace F1 capacity"):
        heats.add_charge(store, "sam", "H-1", "scrap", "Steel scrap", 300_001)
    with pytest.raises(ValidationError):
        heats.add_charge(store, "sam", "H-1", "scrap", "Steel scrap", 0)
    with pytest.raises(ValidationError):
        heats.add_charge(store, "sam", "H-1", "moon_rock", "x", 1000)
    # The refused lines left no trace.
    assert heats.get_heat(store, "H-1")["charge_lines"] == 2
