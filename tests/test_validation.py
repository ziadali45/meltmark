"""Process validation: criteria freeze outside draft, runs must cover
every criterion, approval needs a passing run and supersedes."""

from pathlib import Path

import pytest

from meltmark import validation, validation_approval
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _protocol(store: Store, code: str = "VP-1", **kwargs: str) -> None:
    validation.create_protocol(store, ACTOR, code, "pouring", "pq", part_number="PH-100", **kwargs)
    validation.add_criterion(
        store,
        ACTOR,
        f"{code}-C1",
        code,
        "pour_temp_c",
        "range",
        limit_low=1380,
        limit_high=1420,
        unit="C",
    )
    validation.add_criterion(
        store,
        ACTOR,
        f"{code}-C2",
        code,
        "fill_seconds",
        "max",
        limit_high=45,
        unit="s",
    )


def test_run_pass_fail_and_coverage(store: Store) -> None:
    _protocol(store)
    with pytest.raises(ValidationError, match="missing"):
        validation.record_run(store, ACTOR, "VR-0", "VP-1", {"pour_temp_c": 1400})
    failed = validation.record_run(
        store,
        ACTOR,
        "VR-1",
        "VP-1",
        {"pour_temp_c": 1450, "fill_seconds": 40},
        run_on="2027-01-10",
    )
    assert failed["result"] == "fail"
    by_name = {m["criterion_name"]: m["passed"] for m in failed["measurements"]}
    assert by_name == {"fill_seconds": True, "pour_temp_c": False}
    with pytest.raises(ConflictError, match="no passing run"):
        validation_approval.approve_protocol(store, ACTOR, "VP-1", "quality lead", "2028-01-01")
    passed = validation.record_run(
        store,
        ACTOR,
        "VR-2",
        "VP-1",
        {"pour_temp_c": 1400, "fill_seconds": 40},
        run_on="2027-01-12",
    )
    assert passed["result"] == "pass"
    approved = validation_approval.approve_protocol(
        store,
        ACTOR,
        "VP-1",
        "quality lead",
        "2028-01-01",
        approved_on="2027-01-15",
    )
    assert approved["status"] == "approved"
    with pytest.raises(ConflictError, match="criteria are frozen"):
        validation.add_criterion(store, ACTOR, "VP-1-C3", "VP-1", "extra", "min", limit_low=1)


def test_supersession_and_report(store: Store) -> None:
    _protocol(store)
    validation.record_run(
        store,
        ACTOR,
        "VR-1",
        "VP-1",
        {"pour_temp_c": 1400, "fill_seconds": 40},
    )
    validation_approval.approve_protocol(
        store, ACTOR, "VP-1", "lead", "2027-06-01", approved_on="2027-01-15"
    )
    _protocol(store, "VP-2", supersedes_code="VP-1")
    validation.record_run(
        store,
        ACTOR,
        "VR-2",
        "VP-2",
        {"pour_temp_c": 1395, "fill_seconds": 42},
    )
    validation_approval.approve_protocol(
        store, ACTOR, "VP-2", "lead", "2028-06-01", approved_on="2027-05-01"
    )
    assert validation.get_protocol(store, "VP-1")["status"] == "superseded"
    report = validation_approval.validation_report(store, as_of="2028-05-20")
    assert [row["code"] for row in report["expiring_soon"]] == ["VP-2"]
    report = validation_approval.validation_report(store, as_of="2028-07-01")
    assert [row["code"] for row in report["expired"]] == ["VP-2"]


def test_criterion_validation(store: Store) -> None:
    validation.create_protocol(store, ACTOR, "VP-9", "heat treat", "oq")
    with pytest.raises(ValidationError, match="needs limit_low"):
        validation.add_criterion(store, ACTOR, "C-1", "VP-9", "temp", "min")
    with pytest.raises(ValidationError, match="cannot exceed"):
        validation.add_criterion(
            store,
            ACTOR,
            "C-2",
            "VP-9",
            "temp",
            "range",
            limit_low=10,
            limit_high=5,
        )
    with pytest.raises(ValidationError, match="no criteria"):
        validation.record_run(store, ACTOR, "VR-9", "VP-9", {})


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _protocol(foundry)
    validation.record_run(
        foundry,
        ACTOR,
        "VR-1",
        "VP-1",
        {"pour_temp_c": 1400, "fill_seconds": 40},
    )
    validation_approval.approve_protocol(
        foundry, ACTOR, "VP-1", "lead", "2028-01-01", approved_on="2027-01-15"
    )
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        protocol = validation.get_protocol(fresh, "VP-1")
        assert protocol["status"] == "approved"
        assert len(protocol["criteria"]) == 2
        assert protocol["runs"][0]["result"] == "pass"
    finally:
        fresh.close()
