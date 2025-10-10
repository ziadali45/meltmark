"""Wax room: temperature window and quarantined batch refusal,
pattern yield, high-ash reporting, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import wax_room
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _room(store: Store) -> None:
    wax_room.create_injector(store, ACTOR, "WX-1", "Injector 1", temp_min_c=55, temp_max_c=65)
    wax_room.create_batch(store, ACTOR, "WB-1", 500, kind="reclaimed", ash_bp=80)


def test_injection_yield_and_grams(foundry: Store) -> None:
    _room(foundry)
    injector = wax_room.record_injection(
        foundry, ACTOR, "IN-1", "WX-1", "WB-1", 60, 190, scrap_patterns=10, wax_kg=38
    )
    assert injector["yield_bp"] == 9500
    assert injector["grams_per_good_pattern"] == 200
    report = wax_room.report(foundry)
    assert report["high_ash_batches"][0]["code"] == "WB-1"
    assert report["wax_stock_kg"] == 500


def test_outside_window_refused(foundry: Store) -> None:
    _room(foundry)
    with pytest.raises(ConflictError, match="outside the"):
        wax_room.record_injection(foundry, ACTOR, "IN-1", "WX-1", "WB-1", 70, 10)


def test_quarantined_batch_refused(foundry: Store) -> None:
    _room(foundry)
    wax_room.set_batch_status(foundry, ACTOR, "WB-1", "quarantined")
    with pytest.raises(ConflictError, match="is quarantined"):
        wax_room.record_injection(foundry, ACTOR, "IN-1", "WX-1", "WB-1", 60, 10)
    assert wax_room.report(foundry)["quarantined"] == ["WB-1"]


def test_maintenance_injector_refused(foundry: Store) -> None:
    _room(foundry)
    wax_room.set_injector_status(foundry, ACTOR, "WX-1", "maintenance")
    with pytest.raises(ConflictError, match="is maintenance"):
        wax_room.record_injection(foundry, ACTOR, "IN-1", "WX-1", "WB-1", 60, 10)


def test_wax_room_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _room(foundry)
    wax_room.record_injection(
        foundry, ACTOR, "IN-1", "WX-1", "WB-1", 60, 190, scrap_patterns=10, wax_kg=38
    )
    with restored(foundry, tmp_path) as fresh:
        injector = wax_room.get_injector(fresh, "WX-1")
        assert injector["yield_bp"] == 9500
        assert wax_room.get_batch(fresh, "WB-1")["ash_bp"] == 80
