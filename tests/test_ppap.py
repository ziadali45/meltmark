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
