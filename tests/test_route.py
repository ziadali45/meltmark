import pytest

from meltmark import route
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, seed_lot

STEPS = ["cut_off", "grinding", "heat_treatment", "machining", "coating"]


def _run_step(store: Store, step: str, start: str, end: str) -> dict:
    route.start_step(store, "lee", "LOT-1", step, at=start)
    return route.complete_step(store, "lee", "LOT-1", step, at=end)


def test_route_runs_in_sequence_to_completion(store: Store) -> None:
    seed_lot(store)
    with pytest.raises(ConflictError, match="current step is cut_off"):
        route.start_step(store, ACTOR, "LOT-1", "grinding")
    with pytest.raises(ConflictError, match="is pending"):
        route.complete_step(store, ACTOR, "LOT-1", "cut_off")
    lot = _run_step(store, "cut_off", "2026-12-25T08:00:00+00:00", "2026-12-25T08:45:00+00:00")
    step = next(s for s in lot["route"] if s["step"] == "cut_off")
    assert step["duration_minutes"] == 45
    assert step["operator"] == "lee"
    assert lot["current_step"] == "grinding"
    for index, name in enumerate(STEPS[1:], start=1):
        lot = _run_step(
            store,
            name,
            f"2026-12-25T{8 + index:02d}:00:00+00:00",
            f"2026-12-25T{8 + index:02d}:30:00+00:00",
        )
    assert lot["status"] == "completed"
    assert lot["current_step"] is None
    with pytest.raises(ConflictError, match="route is closed"):
        route.start_step(store, ACTOR, "LOT-1", "coating")


def test_rework_loop_keeps_history(store: Store) -> None:
    seed_lot(store)
    _run_step(store, "cut_off", "2026-12-25T08:00:00+00:00", "2026-12-25T08:30:00+00:00")
    _run_step(store, "grinding", "2026-12-25T09:00:00+00:00", "2026-12-25T09:30:00+00:00")
    with pytest.raises(ValidationError, match="back to shakeout"):
        route.rework_lot(store, ACTOR, "LOT-1", "shakeout", "surface")
    with pytest.raises(ConflictError, match="rework returns to a completed step"):
        route.rework_lot(store, ACTOR, "LOT-1", "machining", "dimensional")
    lot = route.rework_lot(store, ACTOR, "LOT-1", "grinding", "surface")
    assert lot["current_step"] == "grinding"
    grinding = [s for s in lot["route"] if s["step"] == "grinding"]
    assert [(s["attempt"], s["status"], s["reason_code"]) for s in grinding] == [
        (1, "reworked", "surface"),
        (2, "pending", None),
    ]
    # Later steps also got fresh attempts; earlier ones did not.
    coating = [s for s in lot["route"] if s["step"] == "coating"]
    assert [(s["attempt"], s["status"]) for s in coating] == [
        (1, "reworked"),
        (2, "pending"),
    ]
    cut_off = [s for s in lot["route"] if s["step"] == "cut_off"]
    assert len(cut_off) == 1 and cut_off[0]["status"] == "completed"


def test_scrap_during_route(store: Store) -> None:
    seed_lot(store)
    lot = route.scrap_from_lot(store, ACTOR, "LOT-1", 1, "crack")
    assert (lot["quantity_good"], lot["quantity_scrap"], lot["scrap_bp"]) == (3, 1, 2500)
    with pytest.raises(ConflictError, match="cannot scrap 4"):
        route.scrap_from_lot(store, ACTOR, "LOT-1", 4, "crack")
    lot = route.scrap_from_lot(store, ACTOR, "LOT-1", 3, "porosity")
    assert lot["status"] == "scrapped"
    with pytest.raises(ConflictError, match="route is closed"):
        route.scrap_from_lot(store, ACTOR, "LOT-1", 1, "crack")


def test_step_timing_validation(store: Store) -> None:
    seed_lot(store)
    route.start_step(store, ACTOR, "LOT-1", "cut_off", at="2026-12-25T08:00:00+00:00")
    with pytest.raises(ConflictError, match="already in progress"):
        route.start_step(store, ACTOR, "LOT-1", "cut_off")
    with pytest.raises(ValidationError, match="before it started"):
        route.complete_step(store, ACTOR, "LOT-1", "cut_off", at="2026-12-25T07:00:00+00:00")
    lot = route.complete_step(store, ACTOR, "LOT-1", "cut_off", duration_minutes=25)
    step = next(s for s in lot["route"] if s["step"] == "cut_off")
    assert step["duration_minutes"] == 25


def test_rework_missing_step_is_typed_error(store: Store) -> None:
    seed_lot(store)
    # Simulate an imported lot whose route rows are incomplete.
    store.conn.execute("DELETE FROM route_steps WHERE step = 'grinding'")
    store.conn.commit()
    with pytest.raises(ConflictError, match="no grinding route step recorded"):
        route.rework_lot(store, ACTOR, "LOT-1", "grinding", "surface")
