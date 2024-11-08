"""Material declarations: shares derive from substance masses and
submission refuses prohibited or overweight declarations."""

from pathlib import Path

import pytest

from meltmark import declarations
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _draft(store: Store, code: str = "MD-1") -> None:
    declarations.create_declaration(store, ACTOR, code, "PH-100", 10_000, customer_code="ACME")


def test_shares_derive_and_submission_decision_flow(foundry: Store) -> None:
    _draft(foundry)
    declarations.add_substance(
        foundry, ACTOR, "DS-1", "MD-1", "Nickel", "declarable", 250, cas_number="7440-02-0"
    )
    declaration = declarations.add_substance(foundry, ACTOR, "DS-2", "MD-1", "Iron", "other", 9_000)
    assert declaration["declared_bp"] == 9_250
    assert declaration["prohibited_bp"] == 0
    submitted = declarations.submit_declaration(foundry, ACTOR, "MD-1", "2027-01-10")
    assert submitted["status"] == "submitted"
    with pytest.raises(ConflictError, match="substances change while it is a draft"):
        declarations.add_substance(foundry, ACTOR, "DS-3", "MD-1", "Zinc", "other", 10)
    decided = declarations.decide_declaration(
        foundry, ACTOR, "MD-1", "accepted", decided_on="2027-01-15"
    )
    assert decided["status"] == "accepted"


def test_prohibited_and_overweight_refuse_submission(foundry: Store) -> None:
    _draft(foundry)
    declarations.add_substance(foundry, ACTOR, "DS-1", "MD-1", "Lead", "prohibited", 5)
    with pytest.raises(ValidationError, match="prohibited substances"):
        declarations.submit_declaration(foundry, ACTOR, "MD-1")
    _draft(foundry, "MD-2")
    declarations.add_substance(foundry, ACTOR, "DS-2", "MD-2", "Iron", "other", 10_001)
    with pytest.raises(ValidationError, match="exceeds part weight"):
        declarations.submit_declaration(foundry, ACTOR, "MD-2")
    _draft(foundry, "MD-3")
    with pytest.raises(ConflictError, match="declares no substances"):
        declarations.submit_declaration(foundry, ACTOR, "MD-3")


def test_rejection_needs_reason_and_dates_order(foundry: Store) -> None:
    _draft(foundry)
    declarations.add_substance(foundry, ACTOR, "DS-1", "MD-1", "Iron", "other", 9_500)
    declarations.submit_declaration(foundry, ACTOR, "MD-1", "2027-01-10")
    with pytest.raises(ValidationError, match="needs a decision reason"):
        declarations.decide_declaration(foundry, ACTOR, "MD-1", "rejected")
    with pytest.raises(ValidationError, match="before submitted on"):
        declarations.decide_declaration(
            foundry, ACTOR, "MD-1", "rejected", "incomplete", "2027-01-01"
        )
    rejected = declarations.decide_declaration(
        foundry, ACTOR, "MD-1", "rejected", "missing CAS numbers", "2027-01-12"
    )
    assert rejected["decision_reason"] == "missing CAS numbers"


def test_report_acceptance_and_draft_prohibited(foundry: Store) -> None:
    _draft(foundry)
    declarations.add_substance(foundry, ACTOR, "DS-1", "MD-1", "Iron", "other", 9_500)
    declarations.submit_declaration(foundry, ACTOR, "MD-1", "2027-01-10")
    declarations.decide_declaration(foundry, ACTOR, "MD-1", "accepted", decided_on="2027-01-12")
    _draft(foundry, "MD-2")
    declarations.add_substance(foundry, ACTOR, "DS-2", "MD-2", "Lead", "prohibited", 7)
    report = declarations.declarations_report(foundry)
    assert report["accepted"] == 1
    assert report["acceptance_bp"] == 10_000
    assert report["draft_prohibited_g"] == 7
    assert [d["code"] for d in declarations.list_declarations(foundry, part_number="PH-100")] == [
        "MD-1",
        "MD-2",
    ]


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _draft(foundry)
    declarations.add_substance(foundry, ACTOR, "DS-1", "MD-1", "Iron", "other", 9_500)
    declarations.submit_declaration(foundry, ACTOR, "MD-1", "2027-01-10")
    with restored(foundry, tmp_path) as fresh:
        declaration = declarations.get_declaration(fresh, "MD-1")
        assert declaration["status"] == "submitted"
        assert declaration["declared_bp"] == 9_500
        assert declaration["substances"][0]["name"] == "Iron"
