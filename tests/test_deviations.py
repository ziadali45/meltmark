"""Deviations: approval bounds, quantity consumption, expiry,
report flags, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import deviations, deviations_report
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _deviation(store: Store) -> None:
    deviations.create_deviation(
        store,
        ACTOR,
        "DEV-1",
        "ACME",
        "PH-100",
        "Face width +0.15mm over tolerance",
        100,
        reason="pattern wear",
        requested_on="2027-02-01",
    )


def test_approval_and_use(foundry: Store) -> None:
    _deviation(foundry)
    with pytest.raises(ValidationError, match="expiry"):
        deviations.decide_deviation(foundry, ACTOR, "DEV-1", "approved", "acme-sqe")
    with pytest.raises(ConflictError, match="not approved"):
        deviations.use_deviation(foundry, ACTOR, "DEV-1", 10, on="2027-02-10")
    deviations.decide_deviation(
        foundry,
        ACTOR,
        "DEV-1",
        "approved",
        "acme-sqe",
        expires_on="2027-03-01",
        decided_on="2027-02-05",
    )
    row = deviations.use_deviation(foundry, ACTOR, "DEV-1", 40, on="2027-02-10")
    assert row["quantity_remaining"] == 60
    with pytest.raises(ValidationError, match="remain"):
        deviations.use_deviation(foundry, ACTOR, "DEV-1", 61, on="2027-02-10")
    with pytest.raises(ConflictError, match="expired"):
        deviations.use_deviation(foundry, ACTOR, "DEV-1", 10, on="2027-03-02")


def test_report_flags(foundry: Store) -> None:
    _deviation(foundry)
    report = deviations_report.deviation_report(foundry, as_of="2027-02-11")
    assert report["ageing_requests"][0]["age_days"] == 10
    deviations.decide_deviation(
        foundry, ACTOR, "DEV-1", "approved", "acme-sqe", expires_on="2027-02-20"
    )
    report = deviations_report.deviation_report(foundry, as_of="2027-02-15")
    assert report["expiring_or_exhausting"][0]["code"] == "DEV-1"
    report = deviations_report.deviation_report(foundry, as_of="2027-03-01")
    assert report["expired_still_approved"] == ["DEV-1"]


def test_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _deviation(foundry)
    fresh = bundle_round_trip(foundry, tmp_path)
    try:
        row = deviations.get_deviation(fresh, "DEV-1")
        assert row["customer_code"] == "ACME"
        assert row["quantity_limit"] == 100
    finally:
        fresh.close()
