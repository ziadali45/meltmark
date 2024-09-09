"""Sand trend: drift toward a limit and stale batches are flagged."""

from meltmark import sand, sand_trend
from meltmark.store import Store
from seed import ACTOR
from test_sand import make_batch


def test_moisture_drift_flagged(store: Store) -> None:
    make_batch(store)
    for index, moisture in enumerate((320, 350, 390)):
        sand.record_test(
            store,
            ACTOR,
            f"ST-{index}",
            "SAND-1",
            moisture,
            110,
            1_150,
            1_000,
            tested_at=f"2027-02-0{index + 1}T08:00:00+00:00",
        )
    report = sand_trend.sand_trend(store, as_of="2027-02-04")
    assert "SAND-1:moisture_bp" in report["flagged"]
    batch = report["batches"][0]
    assert batch["properties"]["moisture_bp"]["drift"] == "rising_toward_max"
    assert batch["stale"] is False


def test_untested_batch_is_stale(store: Store) -> None:
    make_batch(store)
    report = sand_trend.sand_trend(store, as_of="2027-02-04")
    assert report["flagged"] == ["SAND-1:stale_test"]
