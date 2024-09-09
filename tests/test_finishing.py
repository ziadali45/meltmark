"""Finishing queue: current step grouping, bottleneck, durations."""

from meltmark import finishing, lots, route
from meltmark.store import Store
from seed import ACTOR


def _lot(store: Store) -> None:
    lots.shakeout_lot(store, ACTOR, "LOT-1", "M-1", 4)


def test_queue_groups_by_current_step(poured: Store) -> None:
    _lot(poured)
    report = finishing.finishing_queue(poured, as_of="2027-02-01")
    assert report["lots_in_route"] == 1
    cut_off = next(row for row in report["steps"] if row["step"] == "cut_off")
    assert cut_off["lots_waiting"] == 1
    assert cut_off["castings_waiting"] == 4
    assert report["bottleneck_step"] == "cut_off"
    assert report["unrouted_lots"] == []


def test_durations_and_progress(poured: Store) -> None:
    _lot(poured)
    route.start_step(poured, ACTOR, "LOT-1", "cut_off")
    route.complete_step(poured, ACTOR, "LOT-1", "cut_off", duration_minutes=45)
    report = finishing.finishing_queue(poured, as_of="2027-02-01")
    cut_off = next(row for row in report["steps"] if row["step"] == "cut_off")
    assert cut_off["lots_waiting"] == 0
    assert cut_off["avg_duration_minutes"] == 45
    assert cut_off["p90_duration_minutes"] == 45
    grinding = next(row for row in report["steps"] if row["step"] == "grinding")
    assert grinding["lots_waiting"] == 1
    assert report["bottleneck_step"] == "grinding"
