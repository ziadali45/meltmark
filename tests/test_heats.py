import pytest

from meltmark import alloys, furnaces, heats
from meltmark.errors import ConflictError, TransitionError, ValidationError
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
    with pytest.raises(ConflictError, match="heat code already exists"):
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
    with pytest.raises(ValidationError, match="charge mass must be positive"):
        heats.add_charge(store, "sam", "H-1", "scrap", "Steel scrap", 0)
    with pytest.raises(ValidationError, match="charge kind must be one of"):
        heats.add_charge(store, "sam", "H-1", "moon_rock", "x", 1000)
    # The refused lines left no trace.
    assert heats.get_heat(store, "H-1")["charge_lines"] == 2


def test_melt_pour_yield_and_lining(store: Store) -> None:
    seed(store)
    heats.create_heat(store, "sam", "H-1", "F1", "GJL250")
    with pytest.raises(ConflictError, match="no charge"):
        heats.transition(store, "sam", "H-1", "melted")
    heats.add_charge(store, "sam", "H-1", "pig_iron", "Pig iron", 800_000, 55)
    with pytest.raises(ValidationError, match="outcome"):
        heats.transition(store, "sam", "H-1", "poured")
    heats.transition(store, "sam", "H-1", "melted")
    assert furnaces.get_furnace(store, "F1")["lining_heats"] == 1
    with pytest.raises(ConflictError, match="charge is closed"):
        heats.add_charge(store, "sam", "H-1", "scrap", "late scrap", 1000)
    with pytest.raises(ValidationError, match="exceeds charge"):
        heats.record_outcome(store, "sam", "H-1", 800_001, 1, 0)
    with pytest.raises(ValidationError, match="exceeds poured"):
        heats.record_outcome(store, "sam", "H-1", 780_000, 700_000, 90_000)
    heat = heats.record_outcome(store, "sam", "H-1", 780_000, 624_000, 120_000)
    assert heat["status"] == "poured"
    assert heat["yield_bp"] == 7_800  # 624/800 kg
    assert heat["loss_g"] == 56_000  # 800 - 624 - 120 kg
    with pytest.raises(TransitionError):
        heats.transition(store, "sam", "H-1", "cancelled")


def test_replayed_melt_does_not_recount_lining(store: Store) -> None:
    seed(store)
    heats.create_heat(store, "sam", "H-9", "F1", "GJL250")
    heats.add_charge(store, "sam", "H-9", "pig_iron", "Pig iron", 500_000, 55)
    heats.transition(store, "sam", "H-9", "melted", count_lining=False)
    assert heats.get_heat(store, "H-9")["status"] == "melted"
    assert furnaces.get_furnace(store, "F1")["lining_heats"] == 0


def test_plan_charge_exact_allocation() -> None:
    plan = heats.plan_charge(1_000_000, {"pig_iron": 5000, "returns": 3000, "scrap": 2000})
    assert [(p["kind"], p["mass_g"]) for p in plan] == [
        ("pig_iron", 500_000),
        ("returns", 300_000),
        ("scrap", 200_000),
    ]
    # Awkward total: grams still sum exactly, remainder to the largest fraction.
    plan = heats.plan_charge(999, {"pig_iron": 3333, "returns": 3333, "scrap": 3334})
    assert sum(p["mass_g"] for p in plan) == 999
    assert {p["kind"]: p["mass_g"] for p in plan} == {
        "pig_iron": 333,
        "returns": 333,
        "scrap": 333,
    }
    with pytest.raises(ValidationError, match="not 10000"):
        heats.plan_charge(1000, {"scrap": 5000})
    with pytest.raises(ValidationError, match="charge kind must be one of"):
        heats.plan_charge(1000, {"moon_rock": 10_000})
