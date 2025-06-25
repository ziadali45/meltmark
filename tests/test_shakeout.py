"""Shakeout lines: temperature/cooling verdicts, sand returns,
retired guards and bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import shakeout
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, restored


def _line(store: Store) -> None:
    shakeout.register_line(store, ACTOR, "SO-1", "Shakeout 1", 400, cooling_min_minutes=60)


def test_run_within_limits(foundry: Store) -> None:
    _line(foundry)
    result = shakeout.record_run(
        foundry, ACTOR, "SR-1", "SO-1", "P-100", 500, 350, cooling_minutes=90
    )
    assert result["recorded_run"]["verdict"] == "within"
    assert result["shaken_quantity"] == 500


def test_hot_shakeout_action(foundry: Store) -> None:
    _line(foundry)
    result = shakeout.record_run(
        foundry, ACTOR, "SR-1", "SO-1", "P-100", 500, 520, cooling_minutes=90
    )
    assert result["recorded_run"]["flags"] == ["shakeout_temperature"]


def test_short_cooling_action(foundry: Store) -> None:
    _line(foundry)
    result = shakeout.record_run(
        foundry, ACTOR, "SR-1", "SO-1", "P-100", 500, 350, cooling_minutes=20
    )
    assert result["recorded_run"]["flags"] == ["cooling_time"]


def test_sand_return_per_unit(foundry: Store) -> None:
    _line(foundry)
    shakeout.record_run(foundry, ACTOR, "SR-1", "SO-1", "P-100", 1000, 350, cooling_minutes=90)
    shakeout.record_sand_return(foundry, ACTOR, "RT-1", "SO-1", 8000)
    row = shakeout.line(foundry, "SO-1")
    assert row["sand_returned_kg"] == 8000
    assert row["sand_kg_per_unit_milli"] == 8000


def test_retired_line_closed(foundry: Store) -> None:
    _line(foundry)
    shakeout.set_line_status(foundry, ACTOR, "SO-1", "retired")
    with pytest.raises(ConflictError, match="retired"):
        shakeout.record_run(foundry, ACTOR, "SR-1", "SO-1", "P-100", 10, 350)
    with pytest.raises(ConflictError, match="final"):
        shakeout.set_line_status(foundry, ACTOR, "SO-1", "running")


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _line(foundry)
    shakeout.record_run(foundry, ACTOR, "SR-1", "SO-1", "P-100", 500, 350, cooling_minutes=90)
    shakeout.record_sand_return(foundry, ACTOR, "RT-1", "SO-1", 4000)
    with restored(foundry, tmp_path) as fresh:
        row = shakeout.line(fresh, "SO-1")
        assert row["shaken_quantity"] == 500
        assert row["sand_returned_kg"] == 4000
        assert row["runs"][0]["verdict"] == "within"
