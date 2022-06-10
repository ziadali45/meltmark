import pytest

from meltmark import alloys, furnaces, heats
from meltmark.errors import ConflictError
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
