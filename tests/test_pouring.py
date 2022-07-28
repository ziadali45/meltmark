import pytest

from meltmark import ladles, molds, pouring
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


def _molds(store: Store, count: int) -> None:
    for n in range(1, count + 1):
        molds.create_mold(store, ACTOR, f"M-{n}", "ORD-1", gating_g=8_000, riser_g=6_000)
        molds.allocate_mold(store, ACTOR, f"M-{n}", "H-1")


def test_pour_molds_in_sequence_and_complete(store: Store) -> None:
    _ready(store)
    _molds(store, 2)
    pouring.start_pour(
        store, ACTOR, "P-1", "H-1", "L-1", temp_c=1420, at="2026-12-25T07:00:00+00:00"
    )
    pour = pouring.pour_mold(
        store, ACTOR, "P-1", "M-1", temp_c=1410, at="2026-12-25T07:02:00+00:00"
    )
    assert pour["molds"][0]["sequence"] == 1
    assert pour["molds"][0]["poured_g"] == 64_000  # mold requirement by default
    assert molds.get_mold(store, "M-1")["status"] == "poured"
    with pytest.raises(ValidationError, match="backwards"):
        pouring.pour_mold(store, ACTOR, "P-1", "M-2", at="2026-12-25T07:01:00+00:00")
    pour = pouring.pour_mold(
        store, ACTOR, "P-1", "M-2", poured_g=65_000, at="2026-12-25T07:05:00+00:00"
    )
    assert pour["poured_into_molds_g"] == 129_000
    done = pouring.complete_pour(
        store, ACTOR, "P-1", leftover_g=20_000, at="2026-12-25T07:10:00+00:00"
    )
    assert done["status"] == "completed"
    assert done["leftover_g"] == 20_000
    ladle = ladles.get_ladle(store, "L-1")
    assert ladle["status"] == "available"
    assert ladle["lining_heats"] == 1
    assert ladle["last_preheat_at"] is None  # preheat spent
    with pytest.raises(ConflictError, match="cannot complete"):
        pouring.complete_pour(store, ACTOR, "P-1")


def test_pour_mold_capacity_and_allocation_checks(store: Store) -> None:
    _ready(store)
    _molds(store, 1)
    molds.create_mold(store, ACTOR, "M-9", "ORD-1")  # not allocated
    pouring.start_pour(store, ACTOR, "P-1", "H-1", "L-1", temp_c=1420)
    with pytest.raises(ConflictError, match="allocated to heat None"):
        pouring.pour_mold(store, ACTOR, "P-1", "M-9")
    with pytest.raises(ConflictError, match="exceed ladle"):
        pouring.pour_mold(store, ACTOR, "P-1", "M-1", poured_g=500_001)
    with pytest.raises(ConflictError, match="outside alloy"):
        pouring.pour_mold(store, ACTOR, "P-1", "M-1", temp_c=1500)


def test_cancel_pour_frees_ladle(store: Store) -> None:
    _ready(store)
    _molds(store, 1)
    pouring.start_pour(store, ACTOR, "P-1", "H-1", "L-1")
    with pytest.raises(ConflictError, match="poured no molds"):
        pouring.complete_pour(store, ACTOR, "P-1")
    cancelled = pouring.cancel_pour(store, ACTOR, "P-1")
    assert cancelled["status"] == "cancelled"
    assert ladles.get_ladle(store, "L-1")["status"] == "available"
    pouring.start_pour(store, ACTOR, "P-2", "H-1", "L-1")
    pouring.pour_mold(store, ACTOR, "P-2", "M-1")
    with pytest.raises(ConflictError, match="already poured molds"):
        pouring.cancel_pour(store, ACTOR, "P-2")
