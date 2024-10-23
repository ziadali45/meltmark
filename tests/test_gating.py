"""Gating: yield and ratios derive from areas and masses, approval
needs a passed trial and retires the previous revision."""

from pathlib import Path

import pytest

from meltmark import gating
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _design(store: Store, code: str = "GD-1", revision: str = "A") -> None:
    gating.create_design(
        store, ACTOR, code, "PH-100", "unpressurised", 300, 360, 420,
        casting_g=8_000, gating_g=2_000, revision=revision, pour_time_s=12,
    )  # fmt: skip


def test_yield_and_ratios_derive(foundry: Store) -> None:
    _design(foundry)
    design = gating.get_design(foundry, "GD-1")
    assert design["yield_bp"] == 8_000
    assert design["runner_ratio_milli"] == 1_200
    assert design["ingate_ratio_milli"] == 1_400
    assert gating.approved_design(foundry, "PH-100") is None


def test_approval_needs_passed_trial_and_retires_previous(foundry: Store) -> None:
    _design(foundry)
    with pytest.raises(ConflictError, match="no passed trial"):
        gating.approve_design(foundry, ACTOR, "GD-1", "eng-1")
    trial = gating.record_trial(
        foundry, ACTOR, "GT-1", "GD-1", 10, 9, poured_on="2027-01-10",
        heat_code="H-1", misruns=1,
    )  # fmt: skip
    assert trial["trials"][0]["verdict"] == "fail"
    gating.record_trial(foundry, ACTOR, "GT-2", "GD-1", 10, 10, poured_on="2027-01-11")
    approved = gating.approve_design(foundry, ACTOR, "GD-1", "eng-1", "2027-01-12")
    assert approved["status"] == "approved"
    _design(foundry, "GD-2", revision="B")
    gating.record_trial(foundry, ACTOR, "GT-3", "GD-2", 5, 5, poured_on="2027-02-01")
    gating.approve_design(foundry, ACTOR, "GD-2", "eng-1", "2027-02-02")
    assert gating.get_design(foundry, "GD-1")["status"] == "retired"
    current = gating.approved_design(foundry, "PH-100")
    assert current is not None and current["code"] == "GD-2"
    with pytest.raises(ConflictError, match="trials are closed"):
        gating.record_trial(foundry, ACTOR, "GT-4", "GD-1", 5, 5)


def test_trial_counts_validated(foundry: Store) -> None:
    _design(foundry)
    with pytest.raises(ValidationError, match=r"outside 0\.\.10"):
        gating.record_trial(foundry, ACTOR, "GT-1", "GD-1", 10, 11)
    with pytest.raises(ValidationError, match="misruns 2 exceed"):
        gating.record_trial(foundry, ACTOR, "GT-1", "GD-1", 10, 9, misruns=2)
    with pytest.raises(ValidationError, match="sprue area must be positive"):
        gating.create_design(
            foundry, ACTOR, "GD-9", "PH-9", "stepped", 0, 10, 10,
            casting_g=100, gating_g=10,
        )  # fmt: skip


def test_report_orders_approved_by_yield(foundry: Store) -> None:
    _design(foundry)
    gating.record_trial(foundry, ACTOR, "GT-1", "GD-1", 10, 10, poured_on="2027-01-10")
    gating.approve_design(foundry, ACTOR, "GD-1", "eng-1", "2027-01-11")
    report = gating.gating_report(foundry)
    assert report["approved"] == 1
    assert report["passed_trials"] == 1
    assert report["approved_by_yield"] == [
        {"code": "GD-1", "part_number": "PH-100", "revision": "A", "yield_bp": 8_000}
    ]
    assert [d["code"] for d in gating.list_designs(foundry, part_number="PH-100")] == ["GD-1"]


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _design(foundry)
    gating.record_trial(
        foundry, ACTOR, "GT-1", "GD-1", 10, 10, poured_on="2027-01-10", heat_code="H-1"
    )
    gating.approve_design(foundry, ACTOR, "GD-1", "eng-1", "2027-01-11")
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        restored = gating.get_design(fresh, "GD-1")
        assert restored["status"] == "approved"
        assert restored["yield_bp"] == 8_000
        assert restored["trials"][0]["heat_id"] is not None
    finally:
        fresh.close()
