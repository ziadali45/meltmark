"""Vibration: zones derive from recorded thresholds, closing records
the worst zone, trend compares closed surveys per machine."""

from pathlib import Path

import pytest

from meltmark import vibration
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _survey(store: Store, code: str = "VS-1", day: str = "2027-01-01") -> None:
    vibration.create_survey(store, ACTOR, code, "FAN-1", 2_300, 4_500, 7_100, surveyed_on=day)


def test_zone_boundaries_are_exact(foundry: Store) -> None:
    _survey(foundry)
    survey = vibration.get_survey(foundry, "VS-1")
    assert vibration.zone_for(2_299, survey) == "A"
    assert vibration.zone_for(2_300, survey) == "B"
    assert vibration.zone_for(4_500, survey) == "C"
    assert vibration.zone_for(7_100, survey) == "D"
    with pytest.raises(ValidationError, match="thresholds must increase"):
        vibration.create_survey(foundry, ACTOR, "VS-9", "FAN-1", 4_500, 2_300, 7_100)


def test_close_records_worst_zone(foundry: Store) -> None:
    _survey(foundry)
    with pytest.raises(ConflictError, match="no readings"):
        vibration.close_survey(foundry, ACTOR, "VS-1")
    vibration.record_reading(foundry, ACTOR, "VR-1", "VS-1", "DE bearing", "horizontal", 1_800)
    vibration.record_reading(foundry, ACTOR, "VR-2", "VS-1", "NDE bearing", "axial", 5_000)
    closed = vibration.close_survey(foundry, ACTOR, "VS-1")
    assert closed["worst_zone"] == "C"
    assert closed["zone_counts"] == {"A": 1, "B": 0, "C": 1, "D": 0}
    assert closed["max_velocity_milli"] == 5_000
    with pytest.raises(ConflictError, match="readings are closed"):
        vibration.record_reading(foundry, ACTOR, "VR-3", "VS-1", "DE", "vertical", 900)


def test_trend_reports_zone_change(foundry: Store) -> None:
    _survey(foundry, "VS-1", "2027-01-01")
    vibration.record_reading(foundry, ACTOR, "VR-1", "VS-1", "DE", "horizontal", 3_000)
    vibration.close_survey(foundry, ACTOR, "VS-1")
    _survey(foundry, "VS-2", "2027-03-01")
    vibration.record_reading(foundry, ACTOR, "VR-2", "VS-2", "DE", "horizontal", 8_000)
    vibration.close_survey(foundry, ACTOR, "VS-2")
    trend = vibration.machine_trend(foundry, "FAN-1")
    assert [s["worst_zone"] for s in trend["surveys"]] == ["B", "D"]
    assert trend["zone_change"] == 2
    report = vibration.vibration_report(foundry)
    assert report["alarming"] == 1
    assert report["alarming_surveys"][0]["code"] == "VS-2"


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _survey(foundry)
    vibration.record_reading(foundry, ACTOR, "VR-1", "VS-1", "DE", "horizontal", 5_000)
    vibration.close_survey(foundry, ACTOR, "VS-1")
    with restored(foundry, tmp_path) as fresh:
        survey = vibration.get_survey(fresh, "VS-1")
        assert survey["worst_zone"] == "C"
        assert survey["readings"][0]["zone"] == "C"
        assert [s["code"] for s in vibration.list_surveys(fresh, machine_code="FAN-1")] == ["VS-1"]
