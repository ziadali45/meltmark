"""Mechanical batches: specimen verdicts derive from minima, batch
result derives from specimens, empty batches cannot complete."""

from pathlib import Path

import pytest

from meltmark import mechanical
from meltmark.errors import ConflictError, NotFoundError, ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _batch(store: Store, code: str = "MTB-1") -> None:
    mechanical.create_batch(
        store, ACTOR, code, tested_on="2027-01-10", heat_code="H-1",
        part_number="PH-100", alloy_code="GJL250", standard="EN 1561", lab="LabCo",
    )  # fmt: skip


def test_specimen_verdicts_derive_from_minima(foundry: Store) -> None:
    _batch(foundry)
    batch = mechanical.record_specimen(
        foundry,
        ACTOR,
        "SP-1",
        "MTB-1",
        "tensile",
        "separately_cast",
        tensile_mpa=270,
        yield_mpa=180,
        elongation_bp=800,
        min_tensile_mpa=250,
        min_yield_mpa=170,
        min_elongation_bp=500,
    )
    assert batch["specimens"][0]["verdict"] == "pass"
    batch = mechanical.record_specimen(
        foundry,
        ACTOR,
        "SP-2",
        "MTB-1",
        "tensile",
        "cast_on",
        tensile_mpa=240,
        min_tensile_mpa=250,
    )
    verdicts = {item["code"]: item["verdict"] for item in batch["specimens"]}
    assert verdicts == {"SP-1": "pass", "SP-2": "fail"}
    assert batch["failed_count"] == 1
    assert batch["min_tensile_mpa"] == 240
    done = mechanical.complete_batch(foundry, ACTOR, "MTB-1", "2027-01-12")
    assert done["result"] == "fail"
    with pytest.raises(ConflictError, match="recorded while it is open"):
        mechanical.record_specimen(
            foundry, ACTOR, "SP-3", "MTB-1", "hardness", "cut_from_casting", hardness_hb=210
        )


def test_missing_measurement_against_minimum_fails(foundry: Store) -> None:
    _batch(foundry)
    batch = mechanical.record_specimen(
        foundry,
        ACTOR,
        "SP-1",
        "MTB-1",
        "tensile",
        "separately_cast",
        hardness_hb=200,
        min_tensile_mpa=250,
    )
    assert batch["specimens"][0]["verdict"] == "fail"
    with pytest.raises(ValidationError, match="at least one measured value"):
        mechanical.record_specimen(foundry, ACTOR, "SP-2", "MTB-1", "bend", "cast_on")


def test_batch_needs_heat_or_part_and_specimens(foundry: Store) -> None:
    with pytest.raises(ValidationError, match="heat or a part"):
        mechanical.create_batch(foundry, ACTOR, "MTB-1")
    with pytest.raises(NotFoundError, match="heat not found"):
        mechanical.create_batch(foundry, ACTOR, "MTB-1", heat_code="NOPE")
    _batch(foundry)
    with pytest.raises(ConflictError, match="no specimens"):
        mechanical.complete_batch(foundry, ACTOR, "MTB-1")
    mechanical.record_specimen(
        foundry, ACTOR, "SP-1", "MTB-1", "hardness", "cut_from_casting", hardness_hb=215
    )
    with pytest.raises(ValidationError, match="before tested on"):
        mechanical.complete_batch(foundry, ACTOR, "MTB-1", "2027-01-01")
    assert mechanical.complete_batch(foundry, ACTOR, "MTB-1", "2027-01-10")["result"] == "pass"


def test_report_pass_rate_and_alloy_tensile(foundry: Store) -> None:
    _batch(foundry)
    mechanical.record_specimen(
        foundry,
        ACTOR,
        "SP-1",
        "MTB-1",
        "tensile",
        "separately_cast",
        tensile_mpa=270,
        min_tensile_mpa=250,
    )
    mechanical.record_specimen(
        foundry,
        ACTOR,
        "SP-2",
        "MTB-1",
        "tensile",
        "separately_cast",
        tensile_mpa=290,
        min_tensile_mpa=250,
    )
    mechanical.complete_batch(foundry, ACTOR, "MTB-1", "2027-01-11")
    _batch(foundry, "MTB-2")
    mechanical.record_specimen(
        foundry,
        ACTOR,
        "SP-3",
        "MTB-2",
        "tensile",
        "cast_on",
        tensile_mpa=200,
        min_tensile_mpa=250,
    )
    mechanical.complete_batch(foundry, ACTOR, "MTB-2", "2027-01-11")
    report = mechanical.mechanical_report(foundry)
    assert report["completed"] == 2
    assert report["failed"] == 1
    assert report["pass_rate_bp"] == 5_000
    assert report["by_alloy"] == [
        {
            "alloy_code": "GJL250",
            "specimens": 3,
            "avg_tensile_mpa": 253,
            "min_tensile_mpa": 200,
            "failed": 1,
        }
    ]
    assert [b["code"] for b in mechanical.list_batches(foundry, heat_code="H-1")] == [
        "MTB-1",
        "MTB-2",
    ]


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _batch(foundry)
    mechanical.record_specimen(foundry, ACTOR, "SP-1", "MTB-1", "impact", "cast_on", impact_j=12)
    mechanical.complete_batch(foundry, ACTOR, "MTB-1", "2027-01-11")
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        restored = mechanical.get_batch(fresh, "MTB-1")
        assert restored["result"] == "pass"
        assert restored["heat_code"] == "H-1"
        assert restored["specimens"][0]["impact_j"] == 12
    finally:
        fresh.close()
