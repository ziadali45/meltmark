"""Sample trials: flow, rejection findings, yield, round-trip."""

from pathlib import Path

import pytest

from meltmark import trials
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _trial(store: Store) -> None:
    trials.create_trial(
        store,
        ACTOR,
        "TR-1",
        "ACME",
        "PH-200",
        10,
        alloy_code="GJL250",
        planned_on="2027-02-01",
    )


def test_trial_flow_and_approval(foundry: Store) -> None:
    _trial(foundry)
    with pytest.raises(ConflictError, match="planned"):
        trials.decide_trial(foundry, ACTOR, "TR-1", "approved")
    trials.pour_trial(foundry, ACTOR, "TR-1", 10, 8, poured_on="2027-02-03")
    trials.set_trial_status(foundry, ACTOR, "TR-1", "submitted")
    row = trials.decide_trial(foundry, ACTOR, "TR-1", "approved")
    assert row["status"] == "approved"
    report = trials.trial_report(foundry)
    assert report["trial_yield_bp"] == 8000
    assert report["approved_parts"] == ["PH-200"]


def test_rejection_needs_findings(foundry: Store) -> None:
    _trial(foundry)
    trials.pour_trial(foundry, ACTOR, "TR-1", 5, 5)
    trials.set_trial_status(foundry, ACTOR, "TR-1", "submitted")
    with pytest.raises(ValidationError, match="findings"):
        trials.decide_trial(foundry, ACTOR, "TR-1", "rejected")
    row = trials.decide_trial(foundry, ACTOR, "TR-1", "rejected", findings="shrinkage")
    assert row["findings"] == "shrinkage"


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _trial(foundry)
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        row = trials.get_trial(fresh, "TR-1")
        assert row["customer_code"] == "ACME"
        assert row["alloy_code"] == "GJL250"
    finally:
        fresh.close()
