import pytest

from meltmark import ladles, pouring
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_foundry


def _ready(store: Store) -> None:
    seed_foundry(store, melt_heat=True)
    ladles.create_ladle(store, ACTOR, "L-1", "Ladle 1", 500_000, lining_limit=20)
    ladles.record_preheat(store, ACTOR, "L-1", 900)


def test_start_pour_and_temperature_window(store: Store) -> None:
    _ready(store)
    # Alloy pour temperature is 1400 C, window 1340..1460.
    with pytest.raises(ConflictError, match=r"outside alloy GJL250 window 1340\.\.1460"):
        pouring.start_pour(store, ACTOR, "P-1", "H-1", "L-1", temp_c=1300)
    pour = pouring.start_pour(store, ACTOR, "P-1", "H-1", "L-1", temp_c=1420)
    assert pour["status"] == "open"
    assert pour["heat_code"] == "H-1"
    assert pour["ladle_remaining_g"] == 500_000
    assert ladles.get_ladle(store, "L-1")["status"] == "in_use"
    with pytest.raises(ConflictError, match="not available"):
        pouring.start_pour(store, ACTOR, "P-2", "H-1", "L-1")


def test_start_pour_rejections(store: Store) -> None:
    seed_foundry(store)  # heat still planned
    ladles.create_ladle(store, ACTOR, "L-1", "Ladle 1", 500_000)
    with pytest.raises(ConflictError, match="only melted heats pour"):
        pouring.start_pour(store, ACTOR, "P-1", "H-1", "L-1")
    with pytest.raises(NotFoundError, match="pour not found"):
        pouring.get_pour(store, "NOPE")
    with pytest.raises(ValidationError, match="status"):
        pouring.list_pours(store, status="pouring")


def test_pour_readings_judged_against_window(store: Store) -> None:
    _ready(store)
    pouring.start_pour(store, ACTOR, "P-1", "H-1", "L-1", temp_c=1420)
    pour = pouring.add_reading(store, ACTOR, "P-1", 1405, at="2026-12-25T07:00:00+00:00")
    assert [r["temp_c"] for r in pour["readings"]] == [1405]
    with pytest.raises(ConflictError, match="outside alloy"):
        pouring.add_reading(store, ACTOR, "P-1", 1200)
    # The refused reading was not filed.
    assert len(pouring.get_pour(store, "P-1")["readings"]) == 1
    assert [p["code"] for p in pouring.list_pours(store, status="open")] == ["P-1"]
    assert pouring.list_pours(store, heat_code="H-1")[0]["mold_count"] == 0
