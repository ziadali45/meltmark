"""Heat treatment: failed survey suspends, passing re-survey
restores, expiry gates the cycle."""

from pathlib import Path

import pytest

from meltmark import heat_treatment
from meltmark.errors import ConflictError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _qualify(store: Store) -> None:
    heat_treatment.qualify(store, ACTOR, "HTQ-1", "HT-1", "normalize", 900, 15,
                           "2027-01-01", "2027-12-31")  # fmt: skip


def test_survey_suspends_and_restores(foundry: Store) -> None:
    _qualify(foundry)
    failed = heat_treatment.record_survey(foundry, ACTOR, "SUR-1", "HTQ-1", "tus",
                                          880, 905, "2027-02-01")  # fmt: skip
    assert failed["status"] == "suspended"
    assert failed["surveys"][0]["result"] == "fail"
    with pytest.raises(ConflictError, match="suspended"):
        heat_treatment.require_qualified(foundry, "HT-1", "normalize", "2027-02-02")
    passed = heat_treatment.record_survey(foundry, ACTOR, "SUR-2", "HTQ-1", "tus",
                                          890, 910, "2027-02-10")  # fmt: skip
    assert passed["status"] == "qualified"
    assert (
        heat_treatment.require_qualified(foundry, "HT-1", "normalize", "2027-02-11")["code"]
        == "HTQ-1"
    )


def test_expiry_gate_and_report(foundry: Store) -> None:
    _qualify(foundry)
    with pytest.raises(ConflictError, match="expired"):
        heat_treatment.require_qualified(foundry, "HT-1", "normalize", "2028-01-05")
    with pytest.raises(ConflictError, match="no anneal qualification"):
        heat_treatment.require_qualified(foundry, "HT-1", "anneal", "2027-06-01")
    report = heat_treatment.qualification_report(foundry, as_of="2027-12-15")
    assert report["expiring_soon"] == [{"code": "HTQ-1", "days_left": 16}]
    report = heat_treatment.qualification_report(foundry, as_of="2028-01-05")
    assert report["expired"] == ["HTQ-1"]


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _qualify(foundry)
    heat_treatment.record_survey(foundry, ACTOR, "SUR-1", "HTQ-1", "sat",
                                 895, 905, "2027-02-01")  # fmt: skip
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        qual = heat_treatment.get_qualification(fresh, "HTQ-1")
        assert qual["status"] == "qualified"
        assert qual["surveys"][0]["result"] == "pass"
    finally:
        fresh.close()
