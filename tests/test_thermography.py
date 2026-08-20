"""Thermography: load-corrected delta-T grading, hotspot
lifecycle and the open-severity report."""

from pathlib import Path

import pytest

from meltmark import thermography
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def test_load_correction_squares_the_fraction() -> None:
    assert thermography.corrected_delta_tenth_c(800, 500, 10_000) == 300
    assert thermography.corrected_delta_tenth_c(800, 500, 5000) == 1200
    with pytest.raises(ValidationError, match="load must be"):
        thermography.corrected_delta_tenth_c(800, 500, 1000)


def test_severity_bands() -> None:
    assert thermography.severity_for_delta(50) == "monitor"
    assert thermography.severity_for_delta(150) == "plan"
    assert thermography.severity_for_delta(300) == "urgent"
    assert thermography.severity_for_delta(450) == "immediate"
    assert thermography.severity_for_delta(-20) == "monitor"


def test_survey_hotspot_lifecycle(foundry: Store) -> None:
    thermography.create_survey(foundry, ACTOR, "TH-1", "PANEL-3", "panel", 250)
    survey = thermography.record_hotspot(
        foundry, ACTOR, "HS-1", "TH-1", "L2 lug", 950, 500, load_bp=8000
    )
    hotspot = survey["hotspots"][0]
    assert hotspot["delta_tenth_c"] == 703
    assert hotspot["severity"] == "immediate"
    assert survey["worst_severity"] == "immediate"
    survey = thermography.resolve_hotspot(foundry, ACTOR, "HS-1", resolved_on="2026-06-01")
    assert survey["open_hotspots"] == 0
    assert survey["worst_severity"] is None
    with pytest.raises(ValidationError, match="already resolved"):
        thermography.resolve_hotspot(foundry, ACTOR, "HS-1")


def test_report_counts_open_by_severity(foundry: Store) -> None:
    thermography.create_survey(foundry, ACTOR, "TH-1", "PANEL-3", "panel", 250)
    thermography.create_survey(foundry, ACTOR, "TH-2", "MOTOR-7", "motor", 300)
    thermography.record_hotspot(foundry, ACTOR, "HS-1", "TH-1", "L1 lug", 650, 500)
    thermography.record_hotspot(foundry, ACTOR, "HS-2", "TH-2", "DE bearing", 780, 500)
    thermography.record_hotspot(foundry, ACTOR, "HS-3", "TH-2", "fan cowl", 540, 500)
    thermography.resolve_hotspot(foundry, ACTOR, "HS-3")
    report = thermography.report(foundry)
    assert report["surveys"] == 2
    assert report["open_hotspots"] == 2
    assert report["by_severity"] == {"monitor": 0, "plan": 1, "urgent": 1, "immediate": 0}
    assert report["assets_with_open"] == ["MOTOR-7", "PANEL-3"]
    assert report["worst_open"][0]["code"] == "HS-2"


def test_thermography_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    thermography.create_survey(foundry, ACTOR, "TH-1", "PANEL-3", "panel", 250)
    thermography.record_hotspot(foundry, ACTOR, "HS-1", "TH-1", "L2 lug", 950, 500)
    with restored(foundry, tmp_path) as fresh:
        survey = thermography.get_survey(fresh, "TH-1")
        assert survey["hotspots"][0]["severity"] == "immediate"
        assert survey["asset_code"] == "PANEL-3"
