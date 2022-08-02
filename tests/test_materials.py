import pytest

from meltmark import materials
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_receive_lot_with_certificate(store: Store) -> None:
    lot = materials.create_lot(
        store,
        ACTOR,
        "ING-1",
        "ingot",
        "North Metals",
        2_000_000,
        cost_cents_per_kg=85,
        grade="pig iron 4.2% C",
        reorder_g=500_000,
        received_at="2026-12-20T08:00:00+00:00",
        chemistry_bp={"C": 420, "si": 110},
    )
    assert lot["remaining_g"] == 2_000_000
    assert lot["consumed_g"] == 0
    assert lot["value_cents"] == 170_000
    assert lot["value_remainder_milli_cents"] == 0
    assert lot["low_stock"] is False
    assert lot["chemistry"] == [{"element": "C", "bp": 420}, {"element": "Si", "bp": 110}]


def test_receive_refuses_bad_input(store: Store) -> None:
    with pytest.raises(ValidationError, match="material kind"):
        materials.create_lot(store, ACTOR, "X-1", "unobtainium", "S", 1000)
    with pytest.raises(ValidationError, match="received mass must be positive"):
        materials.create_lot(store, ACTOR, "X-1", "scrap", "S", 0)
    with pytest.raises(ValidationError, match=r"0\.\.100"):
        materials.create_lot(store, ACTOR, "X-1", "scrap", "S", 1000, chemistry_bp={"C": 10_001})
    with pytest.raises(ValidationError, match="timezone"):
        materials.create_lot(
            store, ACTOR, "X-1", "scrap", "S", 1000, received_at="2026-12-20T08:00:00"
        )
    materials.create_lot(store, ACTOR, "X-1", "scrap", "S", 1000)
    with pytest.raises(ConflictError, match="already exists"):
        materials.create_lot(store, ACTOR, "X-1", "scrap", "S", 1000)
    with pytest.raises(NotFoundError, match="material lot not found"):
        materials.get_lot(store, "NOPE")


def test_list_filters_and_low_stock(store: Store) -> None:
    materials.create_lot(store, ACTOR, "SCR-1", "scrap", "Yard", 100_000, reorder_g=100_000)
    materials.create_lot(store, ACTOR, "ING-9", "ingot", "North", 900_000, reorder_g=10_000)
    assert [r["code"] for r in materials.list_lots(store)] == ["SCR-1", "ING-9"]
    assert [r["code"] for r in materials.list_lots(store, kind="ingot")] == ["ING-9"]
    low = materials.list_lots(store, low_only=True)
    assert [r["code"] for r in low] == ["SCR-1"]
    assert low[0]["low_stock"] is True


def test_fifo_charge_draws_oldest_first(foundry: Store) -> None:
    materials.create_lot(
        foundry,
        ACTOR,
        "SCR-A",
        "scrap",
        "Yard",
        100_000,
        cost_cents_per_kg=40,
        received_at="2026-12-18T08:00:00+00:00",
    )
    materials.create_lot(
        foundry,
        ACTOR,
        "SCR-B",
        "scrap",
        "Yard",
        100_000,
        cost_cents_per_kg=50,
        received_at="2026-12-19T08:00:00+00:00",
    )
    heat = materials.charge_from_stock(foundry, ACTOR, "H-1", 150_000, kind="scrap")
    assert heat["stock_consumptions"] == [
        {"lot_code": "SCR-A", "mass_g": 100_000, "mode": "fifo"},
        {"lot_code": "SCR-B", "mass_g": 50_000, "mode": "fifo"},
    ]
    assert materials.get_lot(foundry, "SCR-A")["remaining_g"] == 0
    assert materials.get_lot(foundry, "SCR-B")["remaining_g"] == 50_000
    assert heat["charge"][-1]["material_lot_code"] == "SCR-B"
    # 800 kg at 55 + 100 kg at 40 + 50 kg at 50 cents/kg, exact.
    assert heat["charge_cost_cents"] == 44_000 + 4_000 + 2_500


def test_specified_lot_and_insufficient_stock(foundry: Store) -> None:
    materials.create_lot(foundry, ACTOR, "FE-SI", "ferroalloy", "Alloy Co", 20_000)
    heat = materials.charge_from_stock(foundry, ACTOR, "H-1", 5_000, lot_code="FE-SI")
    assert heat["charge"][-1]["kind"] == "alloying"
    with pytest.raises(ConflictError, match="insufficient lot FE-SI"):
        materials.charge_from_stock(foundry, ACTOR, "H-1", 16_000, lot_code="FE-SI")
    assert materials.get_lot(foundry, "FE-SI")["remaining_g"] == 15_000
    with pytest.raises(ConflictError, match="insufficient ingot stock: 0 g"):
        materials.charge_from_stock(foundry, ACTOR, "H-1", 1_000, kind="ingot")


def test_adjust_and_stock_report(store: Store) -> None:
    materials.create_lot(
        store,
        ACTOR,
        "ING-1",
        "ingot",
        "North",
        100_500,
        cost_cents_per_kg=33,
        reorder_g=200_000,
    )
    materials.create_lot(store, ACTOR, "SCR-1", "scrap", "Yard", 50_000, cost_cents_per_kg=40)
    lot = materials.adjust_lot(store, ACTOR, "ING-1", -500, "stocktake shrinkage")
    assert lot["remaining_g"] == 100_000
    assert lot["received_g"] == 100_500
    lot = materials.adjust_lot(store, ACTOR, "SCR-1", 10_000, "found in bay 3")
    assert (lot["received_g"], lot["remaining_g"]) == (60_000, 60_000)
    with pytest.raises(ConflictError, match="would leave"):
        materials.adjust_lot(store, ACTOR, "SCR-1", -60_001, "too much")
    with pytest.raises(ValidationError, match="must not be zero"):
        materials.adjust_lot(store, ACTOR, "SCR-1", 0, "noop")
    report = materials.stock_report(store)
    # 100 kg at 33 + 60 kg at 40 = 3300 + 2400 cents exactly.
    assert report["total_value_cents"] == 5_700
    assert report["total_value_remainder_milli_cents"] == 0
    assert [r["code"] for r in report["low_stock"]] == ["ING-1"]
    assert {r["kind"]: r["remaining_g"] for r in report["by_kind"]} == {
        "ingot": 100_000,
        "scrap": 60_000,
    }
