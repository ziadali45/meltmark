import pytest

from meltmark import furnaces, ladles, scheduling
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, schedule_cycle, seed_treatment

START = "2026-12-27T08:00:00+00:00"
END = "2026-12-27T12:00:00+00:00"


def test_heat_booking_conflicts_on_furnace(store: Store) -> None:
    seed_treatment(store)
    entry = scheduling.book_entry(store, ACTOR, "SCH-1", "heat", START, END, heat_code="H-1")
    assert entry["asset_kind"] == "furnace"
    assert entry["asset_code"] == "F1"
    assert entry["planned_minutes"] == 240
    with pytest.raises(ConflictError, match="already has heat booking SCH-1"):
        scheduling.book_entry(
            store,
            ACTOR,
            "SCH-2",
            "maintenance",
            "2026-12-27T11:00:00+00:00",
            "2026-12-27T13:00:00+00:00",
            asset_kind="furnace",
            asset_code="F1",
        )
    # Back-to-back is not an overlap.
    scheduling.book_entry(
        store,
        ACTOR,
        "SCH-2",
        "maintenance",
        END,
        "2026-12-27T13:00:00+00:00",
        asset_kind="furnace",
        asset_code="F1",
        title="Inspect lining",
    )
    calendar = scheduling.list_entries(store, asset_code="F1", since=START, until=END)
    assert [row["code"] for row in calendar] == ["SCH-1"]


def test_maintenance_window_blocks_treatment_cycle(store: Store) -> None:
    seed_treatment(store)
    scheduling.book_entry(
        store,
        ACTOR,
        "SCH-M",
        "maintenance",
        "2026-12-26T00:00:00+00:00",
        "2026-12-27T00:00:00+00:00",
        asset_kind="treatment_unit",
        asset_code="OVEN-1",
    )
    with pytest.raises(ConflictError, match="maintenance window SCH-M"):
        schedule_cycle(store)
    scheduling.set_entry_status(store, ACTOR, "SCH-M", "cancelled")
    schedule_cycle(store)
    # Booking the cycle on the calendar does not clash with itself.
    entry = scheduling.book_entry(
        store,
        ACTOR,
        "SCH-T",
        "treatment",
        "2026-12-26T08:00:00+00:00",
        "2026-12-26T12:00:00+00:00",
        cycle_code="TC-1",
    )
    assert entry["asset_code"] == "OVEN-1"


def test_ladle_pour_booking_and_reschedule_audit(store: Store) -> None:
    seed_treatment(store)
    ladles.create_ladle(store, ACTOR, "L-9", "Ladle 9", 500_000)
    scheduling.book_entry(
        store, ACTOR, "SCH-P", "pour", START, END, asset_code="L-9", heat_code="H-1"
    )
    with pytest.raises(ConflictError, match="already has pour booking"):
        scheduling.book_entry(store, ACTOR, "SCH-Q", "pour", START, END, asset_code="L-9")
    moved = scheduling.reschedule_entry(
        store,
        ACTOR,
        "SCH-P",
        "2026-12-28T08:00:00+00:00",
        "2026-12-28T10:00:00+00:00",
        "heat delayed by charge shortage",
    )
    assert moved["starts_at"] == "2026-12-28T08:00:00+00:00"
    assert moved["changes"][0]["old_starts_at"] == START
    assert moved["changes"][0]["reason"] == "heat delayed by charge shortage"
    assert scheduling.set_entry_status(store, ACTOR, "SCH-P", "done")["status"] == "done"
    with pytest.raises(ConflictError, match="SCH-P is done"):
        scheduling.reschedule_entry(store, ACTOR, "SCH-P", START, END, "again")


def test_booking_guards(store: Store) -> None:
    seed_treatment(store)
    with pytest.raises(ValidationError, match="end must be after"):
        scheduling.book_entry(store, ACTOR, "SCH-1", "heat", END, START, heat_code="H-1")
    with pytest.raises(ValidationError, match="needs a heat code"):
        scheduling.book_entry(store, ACTOR, "SCH-1", "heat", START, END)
    with pytest.raises(ValidationError, match="needs a cycle code"):
        scheduling.book_entry(store, ACTOR, "SCH-1", "treatment", START, END)
    with pytest.raises(ValidationError, match="needs a ladle code"):
        scheduling.book_entry(store, ACTOR, "SCH-1", "pour", START, END)
    with pytest.raises(ValidationError, match="needs an asset kind and code"):
        scheduling.book_entry(store, ACTOR, "SCH-1", "maintenance", START, END)
    entry = scheduling.book_entry(store, ACTOR, "SCH-1", "heat", START, END, heat_code="H-1")
    assert entry["status"] == "planned"
    with pytest.raises(ValidationError, match="cannot return to planned"):
        scheduling.set_entry_status(store, ACTOR, "SCH-1", "planned")
    scheduling.set_entry_status(store, ACTOR, "SCH-1", "cancelled")
    with pytest.raises(ConflictError, match="already cancelled"):
        scheduling.set_entry_status(store, ACTOR, "SCH-1", "cancelled")


def test_booking_on_unavailable_asset(store: Store) -> None:
    seed_treatment(store)
    furnaces.set_status(store, ACTOR, "F1", "maintenance")
    with pytest.raises(ConflictError, match="F1 is maintenance"):
        scheduling.book_entry(store, ACTOR, "SCH-1", "heat", START, END, heat_code="H-1")
    furnaces.set_status(store, ACTOR, "F1", "retired")
    with pytest.raises(ConflictError, match="F1 is retired"):
        scheduling.book_entry(
            store,
            ACTOR,
            "SCH-2",
            "maintenance",
            START,
            END,
            asset_kind="furnace",
            asset_code="F1",
        )
