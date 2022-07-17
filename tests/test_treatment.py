import pytest

from meltmark import lots, treatment
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_poured_mold

START = "2026-12-26T08:00:00+00:00"
END = "2026-12-26T12:00:00+00:00"


def _ready(store: Store) -> None:
    seed_poured_mold(store)
    lots.shakeout_lot(store, ACTOR, "LOT-1", "M-1", 4)
    treatment.create_unit(store, ACTOR, "OVEN-1", "Oven 1", "oven", 2_000_000)


def _schedule(store: Store, code: str = "TC-1", start: str = START, end: str = END) -> dict:
    return treatment.schedule_cycle(
        store, ACTOR, code, "OVEN-1", "LOT-1", "normalizing", start, end, 900, 120, 50_000
    )


def test_schedule_cycle(store: Store) -> None:
    _ready(store)
    cycle = _schedule(store)
    assert cycle["status"] == "planned"
    assert cycle["unit_code"] == "OVEN-1"
    assert cycle["lot_code"] == "LOT-1"
    assert cycle["planned_minutes"] == 240
    assert treatment.list_units(store)[0]["cycles"] == 1
    assert [c["code"] for c in treatment.list_cycles(store, unit_code="OVEN-1")] == ["TC-1"]


def test_schedule_overlap_refused(store: Store) -> None:
    _ready(store)
    _schedule(store)
    with pytest.raises(ConflictError, match="overlapping that window"):
        _schedule(store, "TC-2", "2026-12-26T11:00:00+00:00", "2026-12-26T13:00:00+00:00")
    with pytest.raises(ConflictError, match="overlapping that window"):
        _schedule(store, "TC-2", "2026-12-26T07:00:00+00:00", "2026-12-26T08:30:00+00:00")
    # Back-to-back is fine: one ends exactly when the next starts.
    nxt = _schedule(store, "TC-2", END, "2026-12-26T16:00:00+00:00")
    assert nxt["code"] == "TC-2"


def test_schedule_validation(store: Store) -> None:
    _ready(store)
    with pytest.raises(ValidationError, match="planned end must be after"):
        _schedule(store, "TC-1", END, START)
    with pytest.raises(ValidationError, match="peak temperature"):
        treatment.schedule_cycle(
            store, ACTOR, "TC-1", "OVEN-1", "LOT-1", "quench", START, END, 2000, 10, 1000
        )
    with pytest.raises(ConflictError, match="exceeds unit OVEN-1 capacity"):
        treatment.schedule_cycle(
            store, ACTOR, "TC-1", "OVEN-1", "LOT-1", "quench", START, END, 900, 10, 2_000_001
        )
    treatment.set_unit_status(store, ACTOR, "OVEN-1", "maintenance")
    with pytest.raises(ConflictError, match="is maintenance"):
        _schedule(store)
    with pytest.raises(ValidationError, match="unit kind must be one of"):
        treatment.create_unit(store, ACTOR, "X-1", "x", "microwave", 1000)
