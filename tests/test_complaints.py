"""Customer complaints: disciplined step path."""

import pytest

from meltmark import complaints
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR


def test_complaint_path(foundry: Store) -> None:
    complaint = complaints.raise_complaint(
        foundry, ACTOR, "CC-1", "ACME", "porosity in housing",
        severity="critical", part_number="PH-100", quantity=12,
        received_on="2026-12-20", response_due_on="2026-12-22", owner="sam",
    )  # fmt: skip
    assert complaint["status"] == "open"
    with pytest.raises(ConflictError, match="next step is containment"):
        complaints.advance_complaint(foundry, ACTOR, "CC-1", "root_cause", "gas")
    with pytest.raises(ValidationError, match="evidence"):
        complaints.advance_complaint(foundry, ACTOR, "CC-1", "containment", " ")
    complaints.advance_complaint(
        foundry, ACTOR, "CC-1", "containment", "quarantined LOT-9 at customer"
    )
    complaints.advance_complaint(
        foundry, ACTOR, "CC-1", "root_cause", "wet charge, hydrogen pickup"
    )
    complaints.advance_complaint(
        foundry, ACTOR, "CC-1", "corrective_action", "charge drying step added"
    )
    complaints.advance_complaint(
        foundry, ACTOR, "CC-1", "verification", "three heats clean, x-ray sample"
    )
    closed = complaints.advance_complaint(
        foundry, ACTOR, "CC-1", "closed", "customer accepted 8D",
        closed_on="2026-12-25",
    )  # fmt: skip
    assert closed["status"] == "closed"
    assert closed["closed_on"] == "2026-12-25"


def test_complaint_report(foundry: Store) -> None:
    complaints.raise_complaint(
        foundry, ACTOR, "CC-1", "ACME", "porosity", severity="critical",
        part_number="PH-100", received_on="2026-12-20",
        response_due_on="2026-12-22",
    )  # fmt: skip
    complaints.raise_complaint(
        foundry, ACTOR, "CC-2", "ACME", "porosity again", severity="major",
        part_number="PH-100", received_on="2026-12-24",
    )  # fmt: skip
    report = complaints.complaint_report(foundry, "2026-12-25")
    assert report["response_overdue"] == ["CC-1"]
    assert report["critical_open"] == ["CC-1"]
    assert report["repeat_parts"] == ["PH-100"]
    assert report["open_by_severity"]["major"] == 1
