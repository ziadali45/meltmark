"""Microstructure: field averages judge the sample against its
recorded nodularity target and ferrite window."""

from pathlib import Path

import pytest

from meltmark import microstructure as micro
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _sample(store: Store, code: str = "MS-1") -> None:
    micro.create_sample(
        store, ACTOR, code, prepared_on="2027-01-10", heat_code="H-1",
        part_number="PH-100", alloy_code="GJS500", location="boss",
        target_nodularity_bp=8_000, ferrite_min_bp=2_000, ferrite_max_bp=6_000,
    )  # fmt: skip


def _field(store: Store, code: str, nodularity: int, ferrite: int) -> None:
    micro.record_field(
        store,
        ACTOR,
        code,
        "MS-1",
        100,
        "nodular",
        6,
        nodularity,
        ferrite,
        10_000 - ferrite,
    )


def test_rating_averages_fields_against_targets(foundry: Store) -> None:
    _sample(foundry)
    _field(foundry, "MF-1", 8_600, 4_000)
    _field(foundry, "MF-2", 8_200, 5_000)
    sample = micro.get_sample(foundry, "MS-1")
    assert sample["avg_nodularity_bp"] == 8_400
    assert sample["avg_ferrite_bp"] == 4_500
    assert sample["avg_pearlite_bp"] == 5_500
    rated = micro.rate_sample(foundry, ACTOR, "MS-1", "2027-01-12")
    assert rated["verdict"] == "pass"
    with pytest.raises(ConflictError, match="fields are recorded while it is open"):
        _field(foundry, "MF-3", 9_000, 4_000)


def test_low_nodularity_or_ferrite_outside_window_fails(foundry: Store) -> None:
    _sample(foundry)
    _field(foundry, "MF-1", 7_000, 4_000)
    assert micro.rate_sample(foundry, ACTOR, "MS-1", "2027-01-11")["verdict"] == "fail"
    micro.create_sample(
        foundry, ACTOR, "MS-2", prepared_on="2027-01-10", part_number="PH-200",
        ferrite_min_bp=2_000, ferrite_max_bp=6_000,
    )  # fmt: skip
    micro.record_field(foundry, ACTOR, "MF-2", "MS-2", 100, "flake", 4, 0, 9_000, 1_000)
    assert micro.rate_sample(foundry, ACTOR, "MS-2", "2027-01-11")["verdict"] == "fail"


def test_field_validation_and_empty_sample(foundry: Store) -> None:
    _sample(foundry)
    with pytest.raises(ConflictError, match="no fields"):
        micro.rate_sample(foundry, ACTOR, "MS-1")
    with pytest.raises(ValidationError, match="exceeds the field"):
        micro.record_field(foundry, ACTOR, "MF-1", "MS-1", 100, "nodular", 6, 8_000, 7_000, 4_000)
    with pytest.raises(ValidationError, match="graphite size"):
        micro.record_field(foundry, ACTOR, "MF-1", "MS-1", 100, "nodular", 9, 8_000, 4_000, 6_000)
    with pytest.raises(ValidationError, match="ferrite minimum is above"):
        micro.create_sample(
            foundry, ACTOR, "MS-9", part_number="PH-9",
            ferrite_min_bp=7_000, ferrite_max_bp=6_000,
        )  # fmt: skip


def test_report_pass_rate_and_alloy_averages(foundry: Store) -> None:
    _sample(foundry)
    _field(foundry, "MF-1", 8_600, 4_000)
    _field(foundry, "MF-2", 8_200, 5_000)
    micro.rate_sample(foundry, ACTOR, "MS-1", "2027-01-12")
    report = micro.microstructure_report(foundry)
    assert report["rated"] == 1
    assert report["pass_rate_bp"] == 10_000
    assert report["by_alloy"] == [
        {
            "alloy_code": "GJS500",
            "fields": 2,
            "avg_nodularity_bp": 8_400,
            "avg_ferrite_bp": 4_500,
        }
    ]
    assert [s["code"] for s in micro.list_samples(foundry, heat_code="H-1")] == ["MS-1"]


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _sample(foundry)
    _field(foundry, "MF-1", 8_600, 4_000)
    micro.rate_sample(foundry, ACTOR, "MS-1", "2027-01-12")
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        restored = micro.get_sample(fresh, "MS-1")
        assert restored["verdict"] == "pass"
        assert restored["heat_code"] == "H-1"
        assert restored["fields"][0]["graphite_form"] == "nodular"
    finally:
        fresh.close()
