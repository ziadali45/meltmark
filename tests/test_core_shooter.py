"""Core shooters: shot yield and amine per core, scrubber
verdict bands, maintenance refusal, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import core_shooter
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _shooter(store: Store) -> None:
    core_shooter.create_shooter(store, ACTOR, "CS-1", "Cold box 1", amine_limit_milli_ppm=5000)


def test_shot_yield_and_amine(foundry: Store) -> None:
    _shooter(foundry)
    machine = core_shooter.record_shot(
        foundry,
        ACTOR,
        "SH-1",
        "CS-1",
        "BOX-9",
        120,
        190,
        amine_ml=3800,
        scrap_cores=10,
    )
    assert machine["yield_bp"] == 9500
    assert machine["amine_ml_per_good_core"] == 20
    assert machine["sand_kg"] == 120
    with pytest.raises(ValidationError, match="at least one core"):
        core_shooter.record_shot(foundry, ACTOR, "SH-2", "CS-1", "BOX-9", 10, 0)


def test_scrubber_verdict_bands(foundry: Store) -> None:
    _shooter(foundry)
    assert core_shooter.scrubber_verdict(5000, 5000) == "pass"
    assert core_shooter.scrubber_verdict(5000, 6000) == "watch"
    assert core_shooter.scrubber_verdict(5000, 6001) == "fail"
    machine = core_shooter.record_reading(foundry, ACTOR, "SR-1", "CS-1", 6500)
    assert machine["latest_verdict"] == "fail"
    report = core_shooter.report(foundry)
    assert report["failing_scrubbers"][0]["code"] == "CS-1"


def test_maintenance_shooter_cannot_shoot(foundry: Store) -> None:
    _shooter(foundry)
    core_shooter.set_shooter_status(foundry, ACTOR, "CS-1", "maintenance")
    with pytest.raises(ConflictError, match="is maintenance"):
        core_shooter.record_shot(foundry, ACTOR, "SH-1", "CS-1", "BOX-9", 10, 5)
    assert core_shooter.report(foundry)["never_measured"] == ["CS-1"]


def test_low_yield_reported(foundry: Store) -> None:
    _shooter(foundry)
    core_shooter.record_shot(foundry, ACTOR, "SH-1", "CS-1", "BOX-9", 120, 80, scrap_cores=20)
    report = core_shooter.report(foundry)
    assert report["low_yield"] == [{"code": "CS-1", "yield_bp": 8000}]


def test_core_shooter_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _shooter(foundry)
    core_shooter.record_shot(
        foundry,
        ACTOR,
        "SH-1",
        "CS-1",
        "BOX-9",
        120,
        190,
        amine_ml=3800,
        scrap_cores=10,
    )
    core_shooter.record_reading(foundry, ACTOR, "SR-1", "CS-1", 6500)
    with restored(foundry, tmp_path) as fresh:
        machine = core_shooter.get_shooter(fresh, "CS-1")
        assert machine["yield_bp"] == 9500
        assert machine["latest_verdict"] == "fail"
        assert machine["shots"][0]["core_box"] == "BOX-9"
