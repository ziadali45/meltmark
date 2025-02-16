"""Silica exposure: the 8-hour TWA and verdict derive from timed
readings against the limit recorded on the sample."""

from pathlib import Path

import pytest

from meltmark import silica
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _sample(store: Store, code: str = "SIL-1", limit: int = 50) -> None:
    silica.create_sample(
        store,
        ACTOR,
        code,
        "shakeout bay",
        "shakeout",
        "op-7",
        sampled_on="2027-01-01",
        limit_ug_m3=limit,
    )


def test_silica_twa_weights_readings_over_480_minutes(foundry: Store) -> None:
    _sample(foundry)
    silica.record_reading(foundry, ACTOR, "SR-1", "SIL-1", 240, 80, "shakeout")
    silica.record_reading(foundry, ACTOR, "SR-2", "SIL-1", 240, 40, "cleaning")
    reported = silica.report_sample(foundry, ACTOR, "SIL-1")
    assert reported["twa_ug_m3"] == 60
    assert reported["verdict"] == "over_limit"
    assert reported["peak_ug_m3"] == 80
    assert reported["sampled_minutes"] == 480


def test_silica_action_level_at_half_the_limit(foundry: Store) -> None:
    _sample(foundry)
    silica.record_reading(foundry, ACTOR, "SR-1", "SIL-1", 480, 25)
    reported = silica.report_sample(foundry, ACTOR, "SIL-1")
    assert reported["twa_ug_m3"] == 25
    assert reported["verdict"] == "action_level"


def test_silica_report_needs_three_quarter_coverage(foundry: Store) -> None:
    _sample(foundry)
    silica.record_reading(foundry, ACTOR, "SR-1", "SIL-1", 240, 10)
    with pytest.raises(ConflictError, match="three quarters"):
        silica.report_sample(foundry, ACTOR, "SIL-1")
    with pytest.raises(ConflictError, match="shift minutes"):
        silica.record_reading(foundry, ACTOR, "SR-2", "SIL-1", 300, 10)
    with pytest.raises(ValidationError, match="not be negative"):
        silica.record_reading(foundry, ACTOR, "SR-3", "SIL-1", 60, -1)


def test_silica_report_ranks_areas_and_tasks(foundry: Store) -> None:
    _sample(foundry)
    silica.record_reading(foundry, ACTOR, "SR-1", "SIL-1", 480, 60)
    silica.report_sample(foundry, ACTOR, "SIL-1")
    report = silica.silica_report(foundry)
    assert report["reported"] == 1
    assert report["over_limit"] == 1
    assert report["avg_twa_milli"] == 60_000
    assert report["by_area"][0]["area"] == "shakeout bay"
    assert report["worst_task"] == {"task": "shakeout", "avg_twa_milli": 60_000}
    assert [s["code"] for s in silica.list_samples(foundry, task="shakeout")] == ["SIL-1"]


def test_silica_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _sample(foundry)
    silica.record_reading(foundry, ACTOR, "SR-1", "SIL-1", 480, 30)
    silica.report_sample(foundry, ACTOR, "SIL-1")
    with restored(foundry, tmp_path) as fresh:
        sample = silica.get_sample(fresh, "SIL-1")
        assert sample["twa_ug_m3"] == 30
        assert sample["verdict"] == "action_level"
        assert sample["sampled_minutes"] == 480
