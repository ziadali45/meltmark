"""Tooling locations: movements, current location, report flags."""

from pathlib import Path

from meltmark import tooling, tooling_locations
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def test_movements_and_current_location(store: Store) -> None:
    tooling.create_tooling(store, ACTOR, "PAT-1", "pattern", "Pump housing")
    tooling_locations.move_tooling(store, ACTOR, "MV-1", "PAT-1", "rack A3", moved_on="2027-01-05")
    row = tooling_locations.move_tooling(
        store,
        ACTOR,
        "MV-2",
        "PAT-1",
        "moulding line 2",
        reason="production",
        moved_on="2027-02-01",
    )
    assert row["current_location"] == "moulding line 2"
    assert row["movements"] == 2


def test_report_flags_unlocated_and_stale(store: Store) -> None:
    tooling.create_tooling(store, ACTOR, "PAT-1", "pattern", "Pump housing")
    tooling.create_tooling(store, ACTOR, "PAT-2", "pattern", "Valve body")
    tooling_locations.move_tooling(store, ACTOR, "MV-1", "PAT-2", "rack B1", moved_on="2025-01-01")
    report = tooling_locations.location_report(store, as_of="2027-02-01")
    assert report["unlocated_active_tools"] == ["PAT-1"]
    assert report["stale_locations"] == ["PAT-2"]
    assert report["by_location"] == {"rack B1": 1}


def test_bundle_round_trip(store: Store, tmp_path: Path) -> None:
    tooling.create_tooling(store, ACTOR, "PAT-1", "pattern", "Pump housing")
    tooling_locations.move_tooling(store, ACTOR, "MV-1", "PAT-1", "rack A3")
    fresh = bundle_round_trip(store, tmp_path)
    try:
        row = tooling_locations.current_location(fresh, "PAT-1")
        assert row["current_location"] == "rack A3"
    finally:
        fresh.close()
