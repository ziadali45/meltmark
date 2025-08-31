"""Consignment stock: book stock from events, withdrawal limits,
count variance shown not overwritten, bundle round-trip."""

from pathlib import Path

import pytest

from meltmark import consignment
from meltmark.errors import ConflictError, ValidationError
from meltmark.store import Store
from seed import ACTOR, restored


def _account(store: Store) -> None:
    consignment.create_account(
        store,
        ACTOR,
        "CA-1",
        "CUST-1",
        "PH-100",
        site="North plant",
        unit_price_cents=1250,
        min_quantity=50,
    )


def test_book_stock_and_values(foundry: Store) -> None:
    _account(foundry)
    consignment.record_event(foundry, ACTOR, "CE-1", "CA-1", "delivery", 100)
    account = consignment.record_event(foundry, ACTOR, "CE-2", "CA-1", "withdrawal", 70)
    assert account["on_hand"] == 30
    assert account["below_minimum"] is True
    assert account["stock_value_cents"] == 37500
    assert account["withdrawn_value_cents"] == 87500
    account = consignment.record_event(foundry, ACTOR, "CE-3", "CA-1", "return", 25)
    assert account["on_hand"] == 55
    assert account["below_minimum"] is False


def test_withdrawal_beyond_book_stock_refused(foundry: Store) -> None:
    _account(foundry)
    consignment.record_event(foundry, ACTOR, "CE-1", "CA-1", "delivery", 40)
    with pytest.raises(ConflictError, match="exceeds book stock 40"):
        consignment.record_event(foundry, ACTOR, "CE-2", "CA-1", "withdrawal", 41)
    with pytest.raises(ValidationError, match="kind must be one of"):
        consignment.record_event(foundry, ACTOR, "CE-3", "CA-1", "shrinkage", 1)


def test_count_variance_never_rewrites_stock(foundry: Store) -> None:
    _account(foundry)
    consignment.record_event(foundry, ACTOR, "CE-1", "CA-1", "delivery", 100)
    account = consignment.record_event(foundry, ACTOR, "CE-2", "CA-1", "count", 97)
    assert account["on_hand"] == 100
    assert account["last_count"] == 97
    assert account["count_variance"] == -3
    report = consignment.report(foundry)
    assert report["count_variances"][0]["variance"] == -3
    assert report["by_customer"][0]["units_on_hand"] == 100


def test_suspended_and_closed_accounts_refuse_events(foundry: Store) -> None:
    _account(foundry)
    consignment.record_event(foundry, ACTOR, "CE-1", "CA-1", "delivery", 100)
    consignment.set_account_status(foundry, ACTOR, "CA-1", "suspended")
    with pytest.raises(ConflictError, match="is suspended"):
        consignment.record_event(foundry, ACTOR, "CE-2", "CA-1", "withdrawal", 10)
    consignment.set_account_status(foundry, ACTOR, "CA-1", "closed")
    with pytest.raises(ConflictError, match="is closed"):
        consignment.record_event(foundry, ACTOR, "CE-3", "CA-1", "count", 100)


def test_consignment_bundle_round_trip(foundry: Store, tmp_path: Path) -> None:
    _account(foundry)
    consignment.record_event(foundry, ACTOR, "CE-1", "CA-1", "delivery", 100)
    consignment.record_event(foundry, ACTOR, "CE-2", "CA-1", "withdrawal", 70)
    with restored(foundry, tmp_path) as fresh:
        account = consignment.get_account(fresh, "CA-1")
        assert account["on_hand"] == 30
        assert account["withdrawn_value_cents"] == 87500
        assert account["site"] == "North plant"
