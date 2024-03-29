"""Customer-specific requirements: lifecycle, evidence rule,
report flags, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import customer_requirements
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _csr(store: Store) -> None:
    customer_requirements.create_requirement(
        store,
        ACTOR,
        "CSR-1",
        "ACME",
        "traceability",
        "Heat number cast into every part",
        source_document="ACME SQM rev 4",
        review_due_on="2027-06-01",
    )


def test_lifecycle_requires_evidence(foundry: Store) -> None:
    _csr(foundry)
    with pytest.raises(ValidationError, match="evidence"):
        customer_requirements.advance_requirement(foundry, ACTOR, "CSR-1", "implemented")
    with pytest.raises(ConflictError, match="cannot become"):
        customer_requirements.advance_requirement(
            foundry, ACTOR, "CSR-1", "verified", implementation="x"
        )
    row = customer_requirements.advance_requirement(
        foundry,
        ACTOR,
        "CSR-1",
        "implemented",
        implementation="pattern plate carries heat-number inserts",
    )
    assert row["status"] == "implemented"
    row = customer_requirements.advance_requirement(
        foundry, ACTOR, "CSR-1", "verified", reviewed_on="2027-02-01"
    )
    assert row["last_reviewed_on"] == "2027-02-01"


def test_report_flags(foundry: Store) -> None:
    report = customer_requirements.requirement_report(foundry, as_of="2027-02-01")
    assert report["ordering_customers_without_register"] == ["ACME"]
    _csr(foundry)
    report = customer_requirements.requirement_report(foundry, as_of="2027-07-01")
    assert report["unimplemented"] == ["CSR-1"]
    assert report["overdue_reviews"] == ["CSR-1"]
    assert report["ordering_customers_without_register"] == []


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _csr(foundry)
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        row = customer_requirements.get_requirement(fresh, "CSR-1")
        assert row["customer_code"] == "ACME"
        assert row["category"] == "traceability"
    finally:
        fresh.close()
