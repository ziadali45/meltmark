import pytest

from meltmark import molds, sand
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def make_batch(store: Store, code: str = "SAND-1") -> dict:
    return sand.create_batch(
        store,
        ACTOR,
        code,
        "Green sand line 1",
        "green",
        moisture_bp=(300, 400),
        permeability=(80, 140),
        green_strength_dkpa=(900, 1_400),
        clay_bp=(800, 1_200),
        cost_cents_per_kg=3,
    )


def test_batch_ranges_are_validated(store: Store) -> None:
    with pytest.raises(ValidationError, match="moisture range"):
        sand.create_batch(
            store, ACTOR, "BAD-1", "Bad", "green", (500, 400), (80, 140), (900, 1_400), (800, 1_200)
        )
    with pytest.raises(ValidationError, match="sand kind"):
        sand.create_batch(
            store, ACTOR, "BAD-2", "Bad", "wet", (300, 400), (80, 140), (900, 1_400), (800, 1_200)
        )
    batch = make_batch(store)
    assert batch["stock_g"] == 0
    assert batch["usable"] is False
    assert batch["latest_test"] is None
    with pytest.raises(ConflictError, match="exists: SAND-1"):
        make_batch(store)


def test_sand_test_judgement_and_warnings(store: Store) -> None:
    make_batch(store)
    good = sand.record_test(store, ACTOR, "ST-1", "SAND-1", 350, 110, 1_150, 1_000)
    assert good["verdict"] == "in_spec"
    assert good["judgement"]["warnings"] == []
    assert sand.get_batch(store, "SAND-1")["usable"] is True
    # Moisture 305 bp sits within a tenth of the 300..400 range edge.
    near = sand.record_test(store, ACTOR, "ST-2", "SAND-1", 305, 110, 1_150, 1_000)
    assert near["verdict"] == "in_spec"
    assert near["judgement"]["warnings"] == ["moisture"]
    wet = sand.record_test(store, ACTOR, "ST-3", "SAND-1", 460, 60, 1_150, 1_000)
    assert wet["verdict"] == "out_of_spec"
    assert wet["judgement"]["failed"] == ["moisture", "permeability"]
    assert sand.get_batch(store, "SAND-1")["usable"] is False
    assert [t["code"] for t in sand.list_tests(store, verdict="out_of_spec")] == ["ST-3"]
    with pytest.raises(ValidationError, match="10000 bp"):
        sand.record_test(store, ACTOR, "ST-4", "SAND-1", 10_001, 110, 1_150, 1_000)


def test_sand_stock_events(store: Store) -> None:
    make_batch(store)
    prepared = sand.record_event(store, ACTOR, "SE-1", "SAND-1", "prepare", 500_000)
    assert prepared["stock_g"] == 500_000
    reclaimed = sand.record_event(store, ACTOR, "SE-2", "SAND-1", "reclaim", 120_000)
    assert reclaimed["stock_g"] == 620_000
    discarded = sand.record_event(store, ACTOR, "SE-3", "SAND-1", "discard", 20_000)
    assert discarded["stock_g"] == 600_000
    adjusted = sand.record_event(store, ACTOR, "SE-4", "SAND-1", "adjust", -5_000)
    assert adjusted["stock_g"] == 595_000
    with pytest.raises(ConflictError, match="cannot remove"):
        sand.record_event(store, ACTOR, "SE-5", "SAND-1", "discard", 600_000)
    with pytest.raises(ValidationError, match="must not be zero"):
        sand.record_event(store, ACTOR, "SE-6", "SAND-1", "adjust", 0)
    sand.set_batch_status(store, ACTOR, "SAND-1", "retired")
    with pytest.raises(ConflictError, match="retired; no new stock"):
        sand.record_event(store, ACTOR, "SE-7", "SAND-1", "prepare", 1_000)


def test_mold_sand_consumption_blocks_out_of_spec(foundry: Store) -> None:
    make_batch(foundry)
    sand.record_event(foundry, ACTOR, "SE-1", "SAND-1", "prepare", 300_000)
    molds.create_mold(foundry, ACTOR, "M-9", "ORD-1")
    with pytest.raises(ConflictError, match="has no test"):
        sand.consume_for_mold(foundry, ACTOR, "M-9", "SAND-1", 180_000)
    sand.record_test(foundry, ACTOR, "ST-1", "SAND-1", 460, 110, 1_150, 1_000)
    with pytest.raises(ConflictError, match="out of spec; mold preparation is blocked"):
        sand.consume_for_mold(foundry, ACTOR, "M-9", "SAND-1", 180_000)
    sand.record_test(foundry, ACTOR, "ST-2", "SAND-1", 305, 110, 1_150, 1_000)
    used = sand.consume_for_mold(foundry, ACTOR, "M-9", "SAND-1", 180_500)
    assert used["warnings"] == ["moisture"]
    # 180500 g at 3 cents/kg is exactly 541500 milli-cents.
    assert used["cost_milli_cents"] == 541_500
    assert used["cost_cents"] == 541
    assert used["cost_remainder_milli_cents"] == 500
    assert sand.get_batch(foundry, "SAND-1")["stock_g"] == 119_500
    cost = sand.mold_sand_cost(foundry, "M-9")
    assert cost["batch_code"] == "SAND-1"
    assert cost["mass_g"] == 180_500
    with pytest.raises(ConflictError, match="already has sand consumption"):
        sand.consume_for_mold(foundry, ACTOR, "M-9", "SAND-1", 1_000)


def test_sand_list_filters(store: Store) -> None:
    make_batch(store)
    sand.create_batch(
        store,
        ACTOR,
        "RESIN-1",
        "Resin core sand",
        "resin",
        moisture_bp=(0, 50),
        permeability=(100, 200),
        green_strength_dkpa=(2_000, 3_000),
        clay_bp=(0, 100),
    )
    assert [b["code"] for b in sand.list_batches(store, kind="resin")] == ["RESIN-1"]
    assert [b["code"] for b in sand.list_batches(store, search="Green")] == ["SAND-1"]
    sand.set_batch_status(store, ACTOR, "RESIN-1", "quarantined")
    assert [b["code"] for b in sand.list_batches(store, status="quarantined")] == ["RESIN-1"]
