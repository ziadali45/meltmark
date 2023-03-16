import pytest

from meltmark import molds, sand, sand_forecast
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR


def _batch(store: Store, code: str = "SAND-1") -> None:
    ranges = {"moisture_bp": (300, 400), "permeability": (80, 140)}
    sand.create_batch(
        store,
        ACTOR,
        code,
        "Green sand line 1",
        "green",
        green_strength_dkpa=(900, 1_400),
        clay_bp=(800, 1_200),
        cost_cents_per_kg=3,
        **ranges,
    )


def test_stock_cover_at_consumption_rate(foundry: Store) -> None:
    _batch(foundry)
    sand.record_event(foundry, ACTOR, "SE-1", "SAND-1", "prepare", 300_000)
    sand.record_test(foundry, ACTOR, "ST-1", "SAND-1", 350, 110, 1_150, 1_000)
    molds.create_mold(foundry, ACTOR, "M-9", "ORD-1")
    sand.consume_for_mold(foundry, ACTOR, "M-9", "SAND-1", 100_000)
    # Pin the consumption date so the rate span is exact.
    foundry.conn.execute(
        "UPDATE mold_sand_consumption SET created_at = '2026-12-01T08:00:00+00:00'"
    )
    foundry.conn.commit()
    result = sand_forecast.stock_cover(foundry, "2026-12-11", warn_days=30)
    batch = result["batches"][0]
    assert batch["stock_g"] == 200_000
    assert batch["consumed_g"] == 100_000
    assert batch["span_days"] == 10
    assert batch["consumed_per_day_g"] == 10_000
    assert batch["cover_days"] == 20
    assert batch["run_out_on"] == "2026-12-31"
    assert batch["low_cover"] is True
    assert result["low_cover_count"] == 1
    with pytest.raises(ValidationError, match="warn days"):
        sand_forecast.stock_cover(foundry, "2026-12-11", warn_days=-1)


def test_stock_cover_never_consumed_and_empty(store: Store) -> None:
    _batch(store)
    _batch(store, "SAND-2")
    sand.record_event(store, ACTOR, "SE-1", "SAND-2", "prepare", 50_000)
    result = sand_forecast.stock_cover(store, "2026-12-11")
    by_code = {batch["batch_code"]: batch for batch in result["batches"]}
    assert by_code["SAND-1"]["cover_note"] == "no stock on hand"
    assert by_code["SAND-1"]["low_cover"] is True
    assert by_code["SAND-2"]["cover_note"] == "never consumed; no rate"
    assert by_code["SAND-2"]["cover_days"] is None
    assert result["low_cover_count"] == 1


def test_test_health_stale_and_out_of_spec(store: Store) -> None:
    _batch(store)
    _batch(store, "SAND-2")
    sand.record_test(
        store,
        ACTOR,
        "ST-1",
        "SAND-1",
        350,
        110,
        1_150,
        1_000,
        tested_at="2026-12-01T08:00:00+00:00",
    )
    sand.record_test(
        store,
        ACTOR,
        "ST-2",
        "SAND-1",
        460,
        110,
        1_150,
        1_000,
        tested_at="2026-12-10T08:00:00+00:00",
    )
    result = sand_forecast.test_health(store, "2026-12-11", stale_days=7)
    by_code = {batch["batch_code"]: batch for batch in result["batches"]}
    assert by_code["SAND-1"]["tests"] == 2
    assert by_code["SAND-1"]["in_spec_bp"] == 5_000
    assert by_code["SAND-1"]["latest_verdict"] == "out_of_spec"
    assert by_code["SAND-1"]["latest_age_days"] == 1
    assert by_code["SAND-1"]["attention_reason"] == "latest test out of spec"
    assert by_code["SAND-2"]["attention_reason"] == "never tested"
    assert by_code["SAND-2"]["in_spec_bp"] is None
    assert result["attention_count"] == 2
    with pytest.raises(ValidationError, match="stale days"):
        sand_forecast.test_health(store, "2026-12-11", stale_days=-1)
