"""Freight: invoice checked against quote, late days derived,
claims settled with recovery, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import freight
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _booking(store: Store) -> None:
    freight.create_carrier(store, ACTOR, "CAR-1", "North Road Freight")
    freight.create_booking(
        store,
        ACTOR,
        "FB-1",
        "CAR-1",
        "Foundry",
        "Customer plant",
        2000,
        145000,
        promised_on="2026-12-20",
    )


def test_invoice_variance_and_late_days(foundry: Store) -> None:
    _booking(foundry)
    booking = freight.record_delivery(foundry, ACTOR, "FB-1", 152000, delivered_on="2026-12-23")
    assert booking["status"] == "delivered"
    assert booking["invoice_variance_cents"] == 7000
    assert booking["late_days"] == 3
    assert booking["cents_per_kg"] == 72
    report = freight.report(foundry)
    assert report["over_invoiced"][0]["variance_cents"] == 7000
    assert report["late_deliveries"][0]["late_days"] == 3
    assert report["by_carrier"][0]["carrier_code"] == "CAR-1"


def test_suspended_carrier_cannot_book(foundry: Store) -> None:
    freight.create_carrier(foundry, ACTOR, "CAR-1", "North Road Freight")
    freight.set_carrier_status(foundry, ACTOR, "CAR-1", "suspended")
    with pytest.raises(ConflictError, match="is suspended"):
        freight.create_booking(
            foundry, ACTOR, "FB-1", "CAR-1", "Foundry", "Customer plant", 100, 5000
        )
    with pytest.raises(ValidationError, match="kind must be one of"):
        freight.create_carrier(foundry, ACTOR, "CAR-2", "Other", kind="zeppelin")


def test_claim_lifecycle(foundry: Store) -> None:
    _booking(foundry)
    with pytest.raises(ConflictError, match="no claim yet"):
        freight.open_claim(foundry, ACTOR, "FC-1", "FB-1", "damage", 40000)
    freight.record_delivery(foundry, ACTOR, "FB-1", 145000, delivered_on="2026-12-20")
    booking = freight.open_claim(foundry, ACTOR, "FC-1", "FB-1", "damage", 40000)
    assert booking["status"] == "claimed"
    assert booking["open_claims"] == 1
    booking = freight.settle_claim(foundry, ACTOR, "FC-1", "settled", 32000)
    assert booking["claims"][0]["recovered_cents"] == 32000
    with pytest.raises(ConflictError, match="status is final"):
        freight.settle_claim(foundry, ACTOR, "FC-1", "rejected")


def test_delivery_twice_refused(foundry: Store) -> None:
    _booking(foundry)
    freight.record_delivery(foundry, ACTOR, "FB-1", 145000, delivered_on="2026-12-20")
    with pytest.raises(ConflictError, match="cannot deliver"):
        freight.record_delivery(foundry, ACTOR, "FB-1", 145000)


def test_freight_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _booking(foundry)
    freight.record_delivery(foundry, ACTOR, "FB-1", 152000, delivered_on="2026-12-23")
    freight.open_claim(foundry, ACTOR, "FC-1", "FB-1", "damage", 40000)
    with restored(foundry, tmp_path) as fresh:
        booking = freight.get_booking(fresh, "FB-1")
        assert booking["carrier_code"] == "CAR-1"
        assert booking["invoice_variance_cents"] == 7000
        assert booking["late_days"] == 3
        assert booking["claims"][0]["claimed_cents"] == 40000
