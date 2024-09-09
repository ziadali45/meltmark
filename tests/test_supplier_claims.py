"""Supplier claims: lifecycle, settlement amount, recovery rate,
bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import supplier_claims, supplier_claims_report, suppliers
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, bundle_round_trip


def _claim(store: Store) -> None:
    suppliers.create_supplier(store, ACTOR, "SUP-1", "Scrap Co")
    supplier_claims.create_claim(
        store,
        ACTOR,
        "CLM-1",
        "SUP-1",
        "sorting",
        "Sorted 40t of contaminated scrap",
        120_000,
        opened_on="2027-02-01",
    )


def test_lifecycle_and_settlement(store: Store) -> None:
    _claim(store)
    with pytest.raises(ConflictError, match="cannot become"):
        supplier_claims.advance_claim(store, ACTOR, "CLM-1", "settled", recovered_cents=1)
    supplier_claims.advance_claim(store, ACTOR, "CLM-1", "submitted", on="2027-02-03")
    supplier_claims.advance_claim(store, ACTOR, "CLM-1", "accepted")
    with pytest.raises(ValidationError, match="recovered amount"):
        supplier_claims.advance_claim(store, ACTOR, "CLM-1", "settled")
    row = supplier_claims.advance_claim(
        store,
        ACTOR,
        "CLM-1",
        "settled",
        recovered_cents=90_000,
        on="2027-02-20",
    )
    assert row["recovered_cents"] == 90_000


def test_recovery_rate(store: Store) -> None:
    _claim(store)
    report = supplier_claims_report.claim_report(store, as_of="2027-02-11")
    assert report["outstanding_cents"] == 120_000
    assert report["outstanding"][0]["age_days"] == 10
    for status in ("submitted", "accepted"):
        supplier_claims.advance_claim(store, ACTOR, "CLM-1", status)
    supplier_claims.advance_claim(store, ACTOR, "CLM-1", "settled", recovered_cents=90_000)
    report = supplier_claims_report.claim_report(store, as_of="2027-03-01")
    assert report["recovery_rate_bp"] == 7500
    assert report["by_supplier"]["SUP-1"]["recovered_cents"] == 90_000


def test_bundle_round_trip(store: Store, tmp_path: Path) -> None:
    _claim(store)
    fresh = bundle_round_trip(store, tmp_path)
    try:
        row = supplier_claims.get_claim(fresh, "CLM-1")
        assert row["supplier_code"] == "SUP-1"
        assert row["claimed_cents"] == 120_000
    finally:
        fresh.close()
