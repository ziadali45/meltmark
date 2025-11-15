"""Health surveillance: enrolment once, refer opens a referral,
overdue tests and referrals, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import surveillance
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _programme(store: Store) -> None:
    surveillance.create_programme(
        store, ACTOR, "HS-NOISE", "Noise surveillance", "noise", interval_days=180
    )
    surveillance.enrol(store, ACTOR, "EN-1", "HS-NOISE", "EMP-101", enrolled_on="2026-01-15")


def test_enrol_once_only(foundry: Store) -> None:
    _programme(foundry)
    with pytest.raises(ConflictError, match="already enrolled"):
        surveillance.enrol(foundry, ACTOR, "EN-2", "HS-NOISE", "EMP-101")
    with pytest.raises(ValidationError, match="kind must be one of"):
        surveillance.create_programme(foundry, ACTOR, "HS-X", "Other", "radiation")


def test_refer_opens_referral(foundry: Store) -> None:
    _programme(foundry)
    surveillance.record_test(foundry, ACTOR, "T-1", "EN-1", "refer", tested_on="2026-02-01")
    report = surveillance.report(foundry, "2026-02-15")
    assert report["open_referrals"][0]["code"] == "T-1-REF"
    assert report["open_referrals"][0]["due_on"] == "2026-03-03"
    surveillance.close_referral(foundry, ACTOR, "T-1-REF")
    assert surveillance.report(foundry, "2026-02-15")["open_referrals"] == []
    with pytest.raises(ConflictError, match="status is final"):
        surveillance.close_referral(foundry, ACTOR, "T-1-REF")


def test_overdue_and_never_tested(foundry: Store) -> None:
    _programme(foundry)
    surveillance.enrol(foundry, ACTOR, "EN-2", "HS-NOISE", "EMP-102", enrolled_on="2026-01-15")
    surveillance.record_test(foundry, ACTOR, "T-1", "EN-1", "pass", tested_on="2026-02-01")
    report = surveillance.report(foundry, "2026-09-01")
    assert len(report["overdue_tests"]) == 2
    assert report["never_tested"][0]["employee_code"] == "EMP-102"
    assert report["enrolled"] == 2


def test_paused_programme_refuses_enrolment(foundry: Store) -> None:
    surveillance.create_programme(foundry, ACTOR, "HS-DUST", "Dust surveillance", "dust")
    surveillance.set_programme_status(foundry, ACTOR, "HS-DUST", "paused")
    with pytest.raises(ConflictError, match="is paused"):
        surveillance.enrol(foundry, ACTOR, "EN-1", "HS-DUST", "EMP-101")


def test_surveillance_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _programme(foundry)
    surveillance.record_test(foundry, ACTOR, "T-1", "EN-1", "refer", tested_on="2026-02-01")
    with restored(foundry, tmp_path) as fresh:
        report = surveillance.report(fresh, "2026-02-15")
        assert report["enrolled"] == 1
        assert report["open_referrals"][0]["employee_code"] == "EMP-101"
        programme = surveillance.get_programme(fresh, "HS-NOISE")
        assert programme["enrolments"][0]["employee_code"] == "EMP-101"
