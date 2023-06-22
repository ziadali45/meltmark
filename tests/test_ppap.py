"""PPAP submissions: element checklist by level."""

import pytest

from meltmark import ppap
from meltmark.errors import ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_level_one_needs_warrant_only(foundry: Store) -> None:
    sub = ppap.create_submission(foundry, ACTOR, "PPAP-1", "PH-100", "ACME", level=1)
    assert sub["missing_elements"] == ["part_submission_warrant"]
    done = ppap.record_element(
        foundry, ACTOR, "E-1", "PPAP-1", "part_submission_warrant",
        reference="PSW-2026-01",
    )  # fmt: skip
    assert done["missing_elements"] == []


def test_level_three_missing_and_reference(foundry: Store) -> None:
    sub = ppap.create_submission(foundry, ACTOR, "PPAP-1", "PH-100", "ACME")
    assert len(sub["missing_elements"]) == 18
    with pytest.raises(ValidationError, match="reference"):
        ppap.record_element(foundry, ACTOR, "E-1", "PPAP-1", "pfmea")
    ppap.record_element(
        foundry, ACTOR, "E-1", "PPAP-1", "appearance_approval",
        status="not_applicable", notes="non-cosmetic casting",
    )  # fmt: skip
    assert "appearance_approval" not in ppap.get_submission(foundry, "PPAP-1")["missing_elements"]


def test_submit_and_interim(foundry: Store) -> None:
    ppap.create_submission(foundry, ACTOR, "PPAP-1", "PH-100", "ACME", level=1)
    with pytest.raises(Exception, match="missing ppap elements"):
        ppap.submit(foundry, ACTOR, "PPAP-1")
    ppap.record_element(
        foundry, ACTOR, "E-1", "PPAP-1", "part_submission_warrant",
        reference="PSW-1",
    )  # fmt: skip
    ppap.submit(foundry, ACTOR, "PPAP-1", "2026-12-20")
    with pytest.raises(ValidationError, match="expiry"):
        ppap.disposition(foundry, ACTOR, "PPAP-1", "interim", "acme-sqe")
    interim = ppap.disposition(
        foundry, ACTOR, "PPAP-1", "interim", "acme-sqe",
        disposition_on="2026-12-21", interim_until="2027-01-10",
    )  # fmt: skip
    assert interim["disposition"] == "interim"
    report = ppap.ppap_report(foundry, "2026-12-25")
    assert report["interim_expiring_soon"] == ["PPAP-1"]
    assert ppap.ppap_report(foundry, "2027-02-01")["interim_expired"] == ["PPAP-1"]
