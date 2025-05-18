"""Fettling cells: wheel-check results, failed-check run block,
shift output and bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import fettling
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _cell(store: Store) -> None:
    fettling.register_cell(store, ACTOR, "FC-1", "Cell 1", "snagging", 300)


def test_check_passes(foundry: Store) -> None:
    _cell(foundry)
    result = fettling.record_check(foundry, ACTOR, "WC-1", "FC-1", 450, extraction_milli_ms=800)
    assert result["recorded_check"]["result"] == "pass"
    assert result["latest_wheel_diameter_mm"] == 450


def test_worn_wheel_fails(foundry: Store) -> None:
    _cell(foundry)
    result = fettling.record_check(foundry, ACTOR, "WC-1", "FC-1", 250)
    assert result["recorded_check"]["result"] == "fail"
    assert result["recorded_check"]["flags"] == ["wheel_diameter"]


def test_failed_check_blocks_running(foundry: Store) -> None:
    _cell(foundry)
    fettling.record_check(foundry, ACTOR, "WC-1", "FC-1", 250)
    with pytest.raises(ConflictError, match="failed its latest"):
        fettling.set_cell_status(foundry, ACTOR, "FC-1", "running")
    fettling.record_check(foundry, ACTOR, "WC-2", "FC-1", 450)
    row = fettling.set_cell_status(foundry, ACTOR, "FC-1", "running")
    assert row["status"] == "running"


def test_shift_minutes_per_unit(foundry: Store) -> None:
    _cell(foundry)
    fettling.record_shift(foundry, ACTOR, "FS-1", "FC-1", "P-100", 200, 400)
    row = fettling.cell(foundry, "FC-1")
    assert row["fettled_quantity"] == 200
    assert row["minutes_per_unit_milli"] == 2000


def test_retired_cell_closed(foundry: Store) -> None:
    _cell(foundry)
    fettling.set_cell_status(foundry, ACTOR, "FC-1", "retired")
    with pytest.raises(ConflictError, match="retired"):
        fettling.record_check(foundry, ACTOR, "WC-1", "FC-1", 450)
    with pytest.raises(ConflictError, match="final"):
        fettling.set_cell_status(foundry, ACTOR, "FC-1", "running")


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _cell(foundry)
    fettling.record_check(foundry, ACTOR, "WC-1", "FC-1", 450, extraction_milli_ms=800)
    fettling.record_shift(foundry, ACTOR, "FS-1", "FC-1", "P-100", 200, 400)
    with restored(foundry, tmp_path) as fresh:
        row = fettling.cell(fresh, "FC-1")
        assert row["latest_result"] == "pass"
        assert row["fettled_quantity"] == 200
        assert row["minutes_per_unit_milli"] == 2000
