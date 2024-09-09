"""Customer quality agreements: clause rules, activation gate,
ppm-judged reviews, coverage windows and the expiry/breach report."""

from pathlib import Path

import pytest

from meltmark import agreements, agreements_report
from meltmark.errors import ConflictError, TransitionError, ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _active(foundry: Store) -> None:
    agreements.create_agreement(
        foundry,
        ACTOR,
        "QA-1",
        "ACME",
        "Acme quality agreement",
        "2027-01-01",
        effective_to="2027-12-31",
        part_number="PH-100",
        review_due_on="2027-06-01",
    )
    agreements.add_clause(foundry, ACTOR, "QA-1-PPM", "QA-1", "ppm_limit", 500)
    agreements.add_clause(foundry, ACTOR, "QA-1-CERT", "QA-1", "certification")
    agreements.transition(foundry, ACTOR, "QA-1", "active")


def test_create_validates_window(foundry: Store) -> None:
    with pytest.raises(ValidationError, match="before effective from"):
        agreements.create_agreement(
            foundry, ACTOR, "QA-X", "ACME", "Bad window", "2027-06-01", effective_to="2027-01-01"
        )
    with pytest.raises(ValidationError, match="review due"):
        agreements.create_agreement(
            foundry,
            ACTOR,
            "QA-Y",
            "ACME",
            "Bad review date",
            "2027-06-01",
            review_due_on="2027-01-01",
        )


def test_clause_rules(foundry: Store) -> None:
    agreements.create_agreement(foundry, ACTOR, "QA-1", "ACME", "Terms", "2027-01-01")
    with pytest.raises(ValidationError, match="needs a limit"):
        agreements.add_clause(foundry, ACTOR, "C-1", "QA-1", "ppm_limit")
    with pytest.raises(ValidationError, match="takes no numeric limit"):
        agreements.add_clause(foundry, ACTOR, "C-2", "QA-1", "certification", 3)
    agreements.add_clause(foundry, ACTOR, "C-3", "QA-1", "ppm_limit", 500)
    with pytest.raises(ConflictError, match="already has a ppm_limit"):
        agreements.add_clause(foundry, ACTOR, "C-4", "QA-1", "ppm_limit", 400)


def test_activation_requires_clauses(foundry: Store) -> None:
    agreements.create_agreement(foundry, ACTOR, "QA-1", "ACME", "Terms", "2027-01-01")
    with pytest.raises(ConflictError, match="no clauses"):
        agreements.transition(foundry, ACTOR, "QA-1", "active")
    agreements.add_clause(foundry, ACTOR, "C-1", "QA-1", "traceability")
    assert agreements.transition(foundry, ACTOR, "QA-1", "active")["status"] == "active"
    with pytest.raises(ConflictError, match="only in draft"):
        agreements.add_clause(foundry, ACTOR, "C-2", "QA-1", "ppm_limit", 100)
    with pytest.raises(TransitionError, match="cannot go"):
        agreements.transition(foundry, ACTOR, "QA-1", "draft")


def test_review_judged_against_ppm_clause(foundry: Store) -> None:
    _active(foundry)
    with pytest.raises(ValidationError, match="cannot be compliant"):
        agreements.record_review(
            foundry, ACTOR, "RV-1", "QA-1", "2027-03-01", "sam", "compliant", measured_ppm=750
        )
    with pytest.raises(ValidationError, match="within the 500 ppm"):
        agreements.record_review(
            foundry, ACTOR, "RV-2", "QA-1", "2027-03-01", "sam", "breach", measured_ppm=250
        )
    reviewed = agreements.record_review(
        foundry, ACTOR, "RV-3", "QA-1", "2027-03-01", "sam", "breach", measured_ppm=750
    )
    assert reviewed["reviews"][0]["outcome"] == "breach"
    ok = agreements.record_review(
        foundry, ACTOR, "RV-4", "QA-1", "2027-06-01", "sam", "compliant", measured_ppm=320
    )
    assert len(ok["reviews"]) == 2


def test_coverage_windows_and_part_preference(foundry: Store) -> None:
    _active(foundry)
    covered = agreements.coverage(foundry, "ACME", "PH-100", "2027-05-01")
    assert covered["covered"] is True
    assert covered["agreement_code"] == "QA-1"
    assert covered["ppm_limit"] == 500
    assert agreements.coverage(foundry, "ACME", "PH-100", "2028-02-01")["covered"] is False
    assert agreements.coverage(foundry, "ACME", "OTHER-9", "2027-05-01")["covered"] is False


def test_report_flags_expiry_breach_and_uncovered(foundry: Store) -> None:
    report = agreements_report.agreement_report(foundry, "2027-01-15")
    assert report["uncovered_customers"] == [{"customer_code": "ACME", "open_orders": 1}]
    _active(foundry)
    agreements.record_review(
        foundry, ACTOR, "RV-1", "QA-1", "2027-03-01", "sam", "breach", measured_ppm=900
    )
    report = agreements_report.agreement_report(foundry, "2027-11-01", within_days=90)
    assert report["active_agreements"] == 1
    assert [row["code"] for row in report["expiring"]] == ["QA-1"]
    assert [row["code"] for row in report["reviews_due"]] == ["QA-1"]
    assert report["breaches"][0]["ppm_limit"] == 500
    assert report["uncovered_customers"] == []


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _active(foundry)
    agreements.record_review(
        foundry, ACTOR, "RV-1", "QA-1", "2027-03-01", "sam", "compliant", measured_ppm=320
    )
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        restored = agreements.get_agreement(fresh, "QA-1")
        assert restored["status"] == "active"
        assert {c["clause_kind"] for c in restored["clauses"]} == {"ppm_limit", "certification"}
        assert restored["reviews"][0]["measured_ppm"] == 320
        assert agreements.coverage(fresh, "ACME", "PH-100", "2027-05-01")["covered"] is True
    finally:
        fresh.close()
